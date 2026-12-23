from pathlib import Path
root=Path("maromi-android")
p=root/"app/src/main/java/id/maromi/maktabah/MainActivity.kt"
s=p.read_text()
s=s.replace("import android.content.Context\n", "import android.content.Context\nimport android.content.Intent\n")
s=s.replace("import androidx.compose.ui.text.font.FontWeight\n", "import androidx.compose.ui.text.font.FontWeight\nimport androidx.compose.ui.text.font.Font\nimport androidx.compose.ui.text.font.FontFamily\n")
s=s.replace("import org.json.JSONObject\n", "import org.json.JSONObject\nimport kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.withContext\nimport java.net.HttpURLConnection\nimport java.net.URL\n")
s=s.replace("private val White = Color.White\n", """private val White = Color.White
private val ArabicFontFamily = FontFamily(
    Font(R.font.amiri_regular, FontWeight.Normal),
    Font(R.font.amiri_bold, FontWeight.Bold)
)
data class RemoteMasail(val id:String, val title:String, val category:String, val description:String, val created:String, val url:String)
private fun fetchRemoteMasail(): List<RemoteMasail> {
    val hosts = listOf("https://maromi.vercel.app", "https://kunnasyah-al-maromi.vercel.app")
    val failures = mutableListOf<String>()
    for (host in hosts) {
        val connection = (URL("$host/api/bahsul-masail").openConnection() as HttpURLConnection)
        try {
            connection.requestMethod = "GET"
            connection.connectTimeout = 15000
            connection.readTimeout = 25000
            connection.setRequestProperty("Accept", "application/json")
            connection.setRequestProperty("User-Agent", "Maktabah-Asyroful-Maromi-Android")
            val code = connection.responseCode
            val stream = if (code in 200..299) connection.inputStream else connection.errorStream
            val body = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }.orEmpty()
            if (code !in 200..299) {
                val detail = try { JSONObject(body).optString("error").ifBlank { body.take(160) } } catch (_: Exception) { body.take(160) }
                failures += "$host: HTTP $code ${detail.ifBlank { "tanpa keterangan" }}"
                continue
            }
            val array = try { JSONObject(body).optJSONArray("items") } catch (e: Exception) {
                throw IllegalStateException("Respons API bukan JSON yang valid: ${e.message}")
            } ?: throw IllegalStateException("Respons API tidak memiliki daftar items.")
            val result = mutableListOf<RemoteMasail>()
            for (i in 0 until array.length()) {
                val item = array.optJSONObject(i) ?: continue
                val path = item.optString("url")
                if (item.optString("title").isBlank() || path.isBlank()) continue
                val fullUrl = if (path.startsWith("http://") || path.startsWith("https://")) path else host + if (path.startsWith("/")) path else "/$path"
                result += RemoteMasail(item.optString("id", i.toString()), item.optString("title"), item.optString("category"), item.optString("description"), item.optString("created"), fullUrl)
            }
            return result
        } catch (e: Exception) {
            failures += "$host: ${e.message ?: e.javaClass.simpleName}"
        } finally {
            connection.disconnect()
        }
    }
    throw IllegalStateException(failures.joinToString(" | ").take(500))
}
""")
start=s.index("@Composable fun MasailScreen(")
end=s.index("@Composable fun AssistantScreen(", start)
new="""@Composable fun MasailScreen(savedItems:JSONArray,onAdd:()->Unit,onDelete:(Int)->Unit,m:Modifier=Modifier){
 val context = LocalContext.current
 var remoteItems by remember { mutableStateOf<List<RemoteMasail>>(emptyList()) }
 var loading by remember { mutableStateOf(true) }
 var error by remember { mutableStateOf("") }
 var refreshKey by remember { mutableIntStateOf(0) }
 var searchInput by remember { mutableStateOf("") }
 var searchQuery by remember { mutableStateOf("") }
 val filteredRemoteItems = remoteItems.filter { doc ->
  val q = searchQuery.trim()
  q.isBlank() || doc.title.contains(q, ignoreCase=true) || doc.category.contains(q, ignoreCase=true) || doc.description.contains(q, ignoreCase=true)
 }
 LaunchedEffect(refreshKey) {
  loading = true
  error = ""
  try { remoteItems = withContext(Dispatchers.IO) { fetchRemoteMasail() } }
  catch (e: Exception) { error = "Gagal memuat dokumen: ${e.message ?: e.javaClass.simpleName}" }
  finally { loading = false }
 }
 Column(m.fillMaxSize().padding(18.dp)) {
  Row(verticalAlignment=Alignment.CenterVertically) {
   Text("Bahtsul Masail",fontSize=23.sp,fontWeight=FontWeight.Bold,color=Forest,modifier=Modifier.weight(1f))
   IconButton(onClick={refreshKey++}) { Icon(Icons.Default.Refresh,"Muat ulang",tint=Forest) }
   Button(onClick=onAdd) { Icon(Icons.Default.Add,null); Text("Tambah") }
  }
  Text("Dokumen terbaru dari website Maktabah Al-Maromi",fontSize=12.sp,color=Muted)
  Spacer(Modifier.height(8.dp))
  Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically) {
   androidx.compose.material3.OutlinedTextField(
    value=searchInput,
    onValueChange={searchInput=it},
    modifier=Modifier.weight(1f),
    singleLine=true,
    placeholder={ Text("Ketik: MBG, zakat, puasa, jual beli…",fontSize=12.sp) },
    leadingIcon={ Icon(Icons.Default.Search,contentDescription="Kata kunci") },
    trailingIcon={ if(searchInput.isNotBlank()) IconButton(onClick={searchInput="";searchQuery=""}) { Icon(Icons.Default.Close,"Hapus pencarian") } },
    shape=RoundedCornerShape(14.dp)
   )
   Spacer(Modifier.width(8.dp))
   Button(onClick={searchQuery=searchInput.trim()},shape=RoundedCornerShape(12.dp)) { Icon(Icons.Default.Search,null); Text("Cari") }
  }
  Spacer(Modifier.height(8.dp))
  when {
   loading -> Row(Modifier.fillMaxWidth().padding(16.dp),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically) { CircularProgressIndicator(modifier=Modifier.size(22.dp),strokeWidth=2.dp); Spacer(Modifier.width(10.dp)); Text("Memuat dokumen online…",fontSize=12.sp,color=Muted) }
   error.isNotBlank() -> Card(colors=CardDefaults.cardColors(containerColor=White)) { Column(Modifier.fillMaxWidth().padding(14.dp)) { Text(error,color=Ink,fontSize=13.sp); TextButton(onClick={refreshKey++}) { Text("Coba lagi") } } }
   remoteItems.isEmpty() -> Text("Belum ada dokumen yang dipublikasikan di website.",fontSize=12.sp,color=Muted,modifier=Modifier.padding(8.dp))
   filteredRemoteItems.isEmpty() -> Text("Tidak ditemukan pembahasan untuk: $searchQuery",fontSize=12.sp,color=Muted,modifier=Modifier.padding(8.dp))
   else -> LazyColumn(Modifier.weight(1f,false),verticalArrangement=Arrangement.spacedBy(8.dp),contentPadding=PaddingValues(bottom=12.dp)) {
    items(filteredRemoteItems) { doc ->
     Card(Modifier.fillMaxWidth().clickable { try { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(doc.url))) } catch (_: Exception) { android.widget.Toast.makeText(context,"Tidak dapat membuka PDF. Periksa aplikasi browser.",android.widget.Toast.LENGTH_LONG).show() } },colors=CardDefaults.cardColors(containerColor=White),shape=RoundedCornerShape(15.dp)) {
      Row(Modifier.fillMaxWidth().padding(13.dp),verticalAlignment=Alignment.CenterVertically) {
       Icon(Icons.Default.PictureAsPdf,null,tint=Gold,modifier=Modifier.size(30.dp))
       Spacer(Modifier.width(10.dp))
       Column(Modifier.weight(1f)) {
        Text(doc.title,fontWeight=FontWeight.Bold,color=Forest,fontSize=14.sp)
        if(doc.category.isNotBlank()) Text(doc.category,color=Gold,fontSize=11.sp)
        if(doc.description.isNotBlank()) Text(doc.description,color=Ink,fontSize=12.sp,maxLines=3)
        if(doc.created.isNotBlank()) Text(doc.created,color=Muted,fontSize=10.sp)
       }
       Icon(Icons.Default.OpenInNew,null,tint=Muted)
      }
     }
    }
   }
  }
  HorizontalDivider(Modifier.padding(vertical=10.dp),color=Gold.copy(alpha=.35f))
  Row(verticalAlignment=Alignment.CenterVertically) { Text("Arsip pribadi",fontWeight=FontWeight.Bold,color=Forest,modifier=Modifier.weight(1f)); Text("${savedItems.length()} catatan",fontSize=11.sp,color=Muted) }
  if(savedItems.length()==0) Text("Belum ada arsip pribadi. Gunakan tombol Tambah untuk menyimpan bahan musyawarah.",fontSize=12.sp,color=Muted,modifier=Modifier.padding(vertical=8.dp))
  else LazyColumn(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(8.dp)) {
   items(savedItems.length()) { i ->
    val o=savedItems.optJSONObject(i)?:JSONObject()
    Card(colors=CardDefaults.cardColors(containerColor=White)) { Row(Modifier.fillMaxWidth().padding(12.dp),verticalAlignment=Alignment.CenterVertically) {
     Column(Modifier.weight(1f)) { Text(o.optString("title"),fontWeight=FontWeight.Bold,color=Forest); Text(o.optString("question"),color=Ink,fontSize=13.sp); Text(o.optString("status"),color=Muted,fontSize=10.sp) }
     IconButton(onClick={onDelete(i)}) { Icon(Icons.Default.Delete,null,tint=Muted) }
    } }
   }
  }
 }
}
"""
s=s[:start]+new+s[end:]
s=s.replace('Text("مَكْتَبَةُ الْمَرَامِي",fontSize=26.sp,color=Gold,fontWeight=FontWeight.Bold)', 'Text("مَكْتَبَةُ الْمَرَامِي",fontSize=26.sp,color=Gold,fontWeight=FontWeight.Bold,fontFamily=ArabicFontFamily)')
s=s.replace('Text("مَكْتَبَةُ الْمَرَامِي",color=Gold,fontSize=27.sp,textAlign=TextAlign.End,modifier=Modifier.fillMaxWidth())', 'Text("مَكْتَبَةُ الْمَرَامِي",color=Gold,fontSize=27.sp,textAlign=TextAlign.End,fontFamily=ArabicFontFamily,modifier=Modifier.fillMaxWidth())')
s=s.replace('Text(b.arabicTitle,fontSize=14.sp,color=Ink)', 'Text(b.arabicTitle,fontSize=14.sp,color=Ink,fontFamily=ArabicFontFamily)')
s=s.replace('Text(b.arabicTitle,fontSize=15.sp,color=Ink)', 'Text(b.arabicTitle,fontSize=15.sp,color=Ink,fontFamily=ArabicFontFamily)')
s=s.replace('Text(b.arabicTitle,fontSize=22.sp,color=Gold,textAlign=TextAlign.End,modifier=Modifier.fillMaxWidth())', 'Text(b.arabicTitle,fontSize=22.sp,color=Gold,textAlign=TextAlign.End,fontFamily=ArabicFontFamily,modifier=Modifier.fillMaxWidth())')
s=s.replace('Text(pages[pageIndex],fontSize=font.sp,lineHeight=(font*1.9f).sp,color=Ink,textAlign=TextAlign.End,modifier=Modifier.fillMaxWidth())', 'Text(pages[pageIndex],fontSize=font.sp,lineHeight=(font*1.9f).sp,color=Ink,textAlign=TextAlign.End,fontFamily=ArabicFontFamily,modifier=Modifier.fillMaxWidth())')
s=s.replace('Text("Versi 1.6.1",fontSize=11.sp,color=Muted)', 'Text("Versi 1.9.0",fontSize=11.sp,color=Muted)')
p.write_text(s)
manifest=root/"app/src/main/AndroidManifest.xml"
m=manifest.read_text().replace('<manifest xmlns:android="http://schemas.android.com/apk/res/android">','<manifest xmlns:android="http://schemas.android.com/apk/res/android">\n    <uses-permission android:name="android.permission.INTERNET" />')
manifest.write_text(m)
build=root/"app/build.gradle.kts"
g=build.read_text().replace("versionCode = 7","versionCode = 9").replace('versionName = "1.6.0"','versionName = "1.9.0"')
if "kotlinx-coroutines-android" not in g:
    g=g.replace('implementation("androidx.navigation:navigation-compose:2.8.5")','implementation("androidx.navigation:navigation-compose:2.8.5")\n    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")')
build.write_text(g)

# Apply the requested new app identity consistently.
src = root/"app/src/main/java/id/maromi/maktabah/MainActivity.kt"
code = src.read_text()
# Remove non-functional demo book entries; keep website Faedah and user-imported books.
code = code.replace("seedBooks+faedahBooks+x", "faedahBooks+x")
code = code.replace("مَكْتَبَةُ الْمَرَامِي", "مكتبة اشرف المرام")
code = code.replace("Maktabah Al-Maromi", "MAKTABAH ASYROFUL MAROMI")
src.write_text(code)
manifest = root/"app/src/main/AndroidManifest.xml"
manifest_text = manifest.read_text()
manifest_text = manifest_text.replace('android:label="Maktabah Al-Maromi"', 'android:label="MAKTABAH ASYROFUL MAROMI"')
manifest.write_text(manifest_text)
