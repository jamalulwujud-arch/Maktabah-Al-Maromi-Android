from pathlib import Path
import re

main=Path("maromi-android/app/src/main/java/id/maromi/maktabah/MainActivity.kt")
s=main.read_text(encoding="utf-8")
if "MAROMI_AI_ALIAS" in s:
    raise SystemExit("Bahtsul Masail AI patch already applied")

s=s.replace("import android.os.Bundle\n", """import android.os.Bundle
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
""", 1)
s=s.replace("import androidx.compose.ui.text.style.TextAlign\n", "import androidx.compose.ui.text.style.TextAlign\nimport androidx.compose.ui.text.input.PasswordVisualTransformation\n", 1)

marker="data class Book(val id:String"
i=s.find(marker)
if i<0: raise SystemExit("Book model marker missing")
helpers=r'''private const val MAROMI_AI_ALIAS="maromi_ai_key_v1"
private const val MAROMI_AI_PREF="maromi_ai_secure"
private fun maromiAiSecretKey():SecretKey {
 val ks=KeyStore.getInstance("AndroidKeyStore").apply{load(null)}
 (ks.getKey(MAROMI_AI_ALIAS,null) as? SecretKey)?.let{return it}
 val kg=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore")
 kg.init(KeyGenParameterSpec.Builder(MAROMI_AI_ALIAS,KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
 return kg.generateKey()
}
private fun saveMaromiAiKey(c:Context,key:String) {
 val p=c.getSharedPreferences(MAROMI_AI_PREF,0)
 if(key.isBlank()){p.edit().remove("key").remove("iv").apply();return}
 val cipher=Cipher.getInstance("AES/GCM/NoPadding").apply{init(Cipher.ENCRYPT_MODE,maromiAiSecretKey())}
 val encrypted=cipher.doFinal(key.trim().toByteArray(Charsets.UTF_8))
 p.edit().putString("iv",Base64.encodeToString(cipher.iv,Base64.NO_WRAP)).putString("key",Base64.encodeToString(encrypted,Base64.NO_WRAP)).apply()
}
private fun readMaromiAiKey(c:Context):String {
 val p=c.getSharedPreferences(MAROMI_AI_PREF,0);val value=p.getString("key",null)?:return ""
 val iv=Base64.decode(p.getString("iv","")?:"",Base64.NO_WRAP)
 val cipher=Cipher.getInstance("AES/GCM/NoPadding").apply{init(Cipher.DECRYPT_MODE,maromiAiSecretKey(),GCMParameterSpec(128,iv))}
 return String(cipher.doFinal(Base64.decode(value,Base64.NO_WRAP)),Charsets.UTF_8)
}
private fun findFiqhReferences(books:List<Book>,question:String):String {
 val words=question.lowercase().split(Regex("[^a-z0-9]+")).filter{it.length>=4}.distinct()
 val map=mapOf("salat" to listOf("الصلاة","صلاة"),"shalat" to listOf("الصلاة","صلاة"),"wudhu" to listOf("الوضوء","وضوء"),"zakat" to listOf("الزكاة","زكاة"),"puasa" to listOf("الصوم","صوم","صيام"),"jual" to listOf("البيع","بيع"),"beli" to listOf("البيع","بيع"),"nikah" to listOf("النكاح","نكاح"),"talak" to listOf("الطلاق","طلاق"),"cerai" to listOf("الطلاق","طلاق"),"haid" to listOf("الحيض","حيض"),"tayamum" to listOf("التيمم","تيمم"),"mandi" to listOf("الغسل","غسل"),"riba" to listOf("الربا","ربا"),"gadai" to listOf("الرهن","رهن"),"sewa" to listOf("الإجارة","إجارة"),"haji" to listOf("الحج","حج"),"qurban" to listOf("الأضحية","أضحية"),"waris" to listOf("الميراث","ميراث"))
 val terms=(Regex("[\\u0621-\\u064A]{3,}").findAll(question).map{it.value}.toList()+words.flatMap{map[it].orEmpty()}).distinct().take(16)
 val found=mutableListOf<String>()
 for(book in books.take(100)) {
  if(book.dbPath.isBlank()) continue
  try {
   val db=SQLiteDatabase.openDatabase(book.dbPath,null,SQLiteDatabase.OPEN_READONLY)
   try {
    db.rawQuery("SELECT partnumber,pagenumber,page FROM pages ORDER BY partnumber,pagenumber,id",null).use{c->
     var count=0
     while(c.moveToNext() && count<2) {
      val page=Html.fromHtml(c.getString(2).orEmpty(),Html.FROM_HTML_MODE_LEGACY).toString()
      if(terms.any{page.contains(it,true)}) {
       found.add("Kitab: "+book.title+" | Pengarang: "+book.author+" | Juz: "+c.getString(0)+" | Halaman: "+c.getString(1)+"\nIbarah: "+page.take(850))
       count++
      }
     }
    }
   } finally {db.close()}
  } catch(_:Exception) {}
  if(found.size>=8) break
 }
 return found.take(8).joinToString("\n\n")
}
private fun askMaromiAi(question:String,key:String,model:String,refs:String):String {
 require(question.isNotBlank()){"Pertanyaan masih kosong."};require(key.isNotBlank()){"API key belum diatur."}
 val system="Anda adalah asisten kajian Bahtsul Masail fikih, prioritaskan mazhab Syafi'i bila relevan. Jawab bahasa Indonesia dengan ringkasan hukum, uraian, batasan kasus, dan rujukan. DILARANG mengarang nama kitab, pengarang, jilid, halaman, kutipan Arab, hadis, atau tautan. Sebut sumber hanya bila benar-benar tercantum dalam BAHAN RUJUKAN yang diberikan. Jika tidak ada rujukan, katakan tidak ditemukan; jangan mengarang. Jangan mengeluarkan fatwa final untuk kasus nyata yang membutuhkan rincian. Sarankan verifikasi kepada guru/ulama kompeten."
 val user="PERTANYAAN:\n"+question+"\n\nBAHAN RUJUKAN KITAB LOKAL:\n"+if(refs.isBlank())"Tidak ada cuplikan kitab lokal yang cocok." else refs
 val conn=URL("https://api.openai.com/v1/chat/completions").openConnection() as HttpURLConnection
 try {
  conn.requestMethod="POST";conn.connectTimeout=20000;conn.readTimeout=90000;conn.doOutput=true
  conn.setRequestProperty("Authorization","Bearer "+key);conn.setRequestProperty("Content-Type","application/json; charset=utf-8")
  val body=JSONObject().put("model",model.ifBlank{"gpt-4o-mini"}).put("temperature",0.2).put("messages",JSONArray().put(JSONObject().put("role","system").put("content",system)).put(JSONObject().put("role","user").put("content",user))).toString()
  conn.outputStream.use{it.write(body.toByteArray(Charsets.UTF_8))}
  val code=conn.responseCode;val stream=if(code in 200..299)conn.inputStream else conn.errorStream
  val raw=stream?.bufferedReader(Charsets.UTF_8)?.use{it.readText()}.orEmpty()
  if(code !in 200..299){val detail=try{JSONObject(raw).optJSONObject("error")?.optString("message")?:raw.take(220)}catch(_:Exception){raw.take(220)};throw IllegalStateException("OpenAI HTTP "+code+": "+detail)}
  val answer=JSONObject(raw).optJSONArray("choices")?.optJSONObject(0)?.optJSONObject("message")?.optString("content").orEmpty().trim()
  if(answer.isBlank())throw IllegalStateException("AI tidak mengembalikan jawaban.")
  return answer
 } finally {conn.disconnect()}
}

'''
s=s[:i]+helpers+s[i:]

old='"Asisten Santri"->AssistantScreen(Modifier.padding(p))'
new='''"Asisten Santri"->AssistantScreen(books,{question,answer->masail.put(JSONObject().put("title",question.take(120)).put("question",question).put("answer",answer).put("status","Jawaban AI · wajib diverifikasi").put("created",System.currentTimeMillis()));saveArray(ctx,"masail",masail);message="Tanya jawab tersimpan di Arsip Bahtsul Masail dan ikut backup."},Modifier.padding(p))'''
if old not in s: raise SystemExit("AssistantScreen call marker missing")
s=s.replace(old,new,1)

a=s.index("@Composable fun AssistantScreen(")
b=s.index("@Composable fun ProfileScreen(",a)
assistant=r'''@Composable fun AssistantScreen(books:List<Book>,onSave:(String,String)->Unit,m:Modifier=Modifier) {
 val context=LocalContext.current
 var question by remember{mutableStateOf("")};var answer by remember{mutableStateOf("")}
 var busy by remember{mutableStateOf(false)};var status by remember{mutableStateOf("")}
 var settings by remember{mutableStateOf(false)};var keyInput by remember{mutableStateOf("")}
 var model by remember{mutableStateOf(context.getSharedPreferences(MAROMI_AI_PREF,0).getString("model","gpt-4o-mini")?:"gpt-4o-mini")}
 val scope=rememberCoroutineScope()
 fun submit() {
  if(question.isBlank()){status="Tuliskan pertanyaan fikih terlebih dahulu.";return}
  val key=try{readMaromiAiKey(context)}catch(_:Exception){""}
  if(key.isBlank()){settings=true;status="Atur API key untuk mengaktifkan Asisten AI.";return}
  val prompt=question.trim();busy=true;answer="";status="Mencari cuplikan kitab dan menyusun jawaban…"
  scope.launch {
   try {
    val refs=withContext(Dispatchers.IO){findFiqhReferences(books,prompt)}
    answer=withContext(Dispatchers.IO){askMaromiAi(prompt,key,model,refs)}
    status=if(refs.isBlank())"Jawaban selesai. Tidak ditemukan cuplikan yang cocok dari kitab impor." else "Jawaban selesai. Cuplikan kitab lokal disertakan."
   } catch(e:Exception){status="Gagal: "+(e.message?:e.javaClass.simpleName)}
   finally{busy=false}
  }
 }
 if(settings) AlertDialog(onDismissRequest={settings=false},title={Text("Pengaturan Asisten AI")},text={Column(verticalArrangement=Arrangement.spacedBy(8.dp)){
  Text("API key disimpan terenkripsi di perangkat ini. Jangan bagikan kunci kepada orang lain.",fontSize=12.sp,color=Muted)
  OutlinedTextField(keyInput,{keyInput=it},label={Text("OpenAI API key")},singleLine=true,visualTransformation=PasswordVisualTransformation())
  OutlinedTextField(model,{model=it},label={Text("Model API")},singleLine=true)
  Text("Contoh: gpt-4o-mini. Penggunaan API ditagih terpisah; langganan ChatGPT tidak termasuk saldo API.",fontSize=11.sp,color=Muted)
 }},confirmButton={TextButton(onClick={try{if(keyInput.isNotBlank())saveMaromiAiKey(context,keyInput);context.getSharedPreferences(MAROMI_AI_PREF,0).edit().putString("model",model.trim().ifBlank{"gpt-4o-mini"}).apply();keyInput="";settings=false;status="Pengaturan AI tersimpan."}catch(e:Exception){status="Gagal menyimpan: "+e.message}}){Text("Simpan")}},dismissButton={TextButton(onClick={settings=false}){Text("Batal")}})
 Column(m.fillMaxSize().padding(18.dp),verticalArrangement=Arrangement.spacedBy(10.dp)) {
  Row(verticalAlignment=Alignment.CenterVertically){Column(Modifier.weight(1f)){Text("Asisten Bahtsul Masail",fontSize=22.sp,fontWeight=FontWeight.Bold,color=Forest);Text("Tanya jawab fikih berbantuan AI dan kitab impor",fontSize=11.sp,color=Muted)};IconButton(onClick={settings=true}){Icon(Icons.Default.Settings,"Pengaturan AI",tint=Forest)}}
  Card(colors=CardDefaults.cardColors(containerColor=White)){Column(Modifier.padding(13.dp),verticalArrangement=Arrangement.spacedBy(6.dp)){
   Text("Tanyakan masalah fikih",fontWeight=FontWeight.Bold,color=Forest)
   OutlinedTextField(question,{question=it},Modifier.fillMaxWidth(),minLines=3,maxLines=6,placeholder={Text("Contoh: Bagaimana hukum menjamak salat karena hujan menurut mazhab Syafi'i?")})
   Row(horizontalArrangement=Arrangement.spacedBy(8.dp),verticalAlignment=Alignment.CenterVertically){Button(onClick={submit()},enabled=!busy,modifier=Modifier.weight(1f)){if(busy)CircularProgressIndicator(Modifier.size(16.dp),strokeWidth=2.dp,color=White) else Icon(Icons.Default.AutoAwesome,null);Spacer(Modifier.width(6.dp));Text(if(busy)"Memproses" else "Tanyakan")};OutlinedButton(onClick={question="";answer="";status=""},enabled=!busy){Text("Bersihkan")}}
  }}
  if(status.isNotBlank())Text(status,fontSize=11.sp,color=Muted)
  if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
  if(answer.isNotBlank()){
   Row(verticalAlignment=Alignment.CenterVertically){Text("Jawaban AI",fontWeight=FontWeight.Bold,color=Forest,modifier=Modifier.weight(1f));TextButton(onClick={onSave(question.trim(),answer)}){Icon(Icons.Default.BookmarkAdd,null);Text("Simpan arsip")}}
   Card(Modifier.weight(1f),colors=CardDefaults.cardColors(containerColor=White)){Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(14.dp)){Text(answer,color=Ink,fontSize=14.sp,lineHeight=22.sp);Spacer(Modifier.height(12.dp));HorizontalDivider(color=Cream);Text("Jawaban AI bukan fatwa. Periksa ibarah, cetakan, halaman, dan konteks kepada guru/ahli.",fontSize=11.sp,color=Muted,modifier=Modifier.padding(top=9.dp))}}
  } else {
   Card(Modifier.fillMaxWidth(),colors=CardDefaults.cardColors(containerColor=White)){Column(Modifier.padding(13.dp),verticalArrangement=Arrangement.spacedBy(5.dp)){
    Text("Sumber rujukan",fontWeight=FontWeight.Bold,color=Forest)
    Text("Asisten mencari teks pada kitab SQLite yang sudah diimpor. Nama kitab, juz, dan halaman hanya disebut jika benar-benar tersedia. Jika tidak ditemukan, AI diminta menyatakan keterbatasan dan tidak mengarang referensi.",fontSize=12.sp,color=Ink,lineHeight=18.sp)
    Text("Kitab terimpor: "+books.size,fontSize=11.sp,color=Muted)
   }}
  }
 }
}

'''
s=s[:a]+assistant+s[b:]

# Add embedded reference website as a second tab in Bahtsul Masail.
needle=''' var searchQuery by remember { mutableStateOf("") }
 val filteredRemoteItems'''
replacement=''' var searchQuery by remember { mutableStateOf("") }
 var showWebsite by remember { mutableStateOf(false) }
 val referenceWebView=remember(context){WebView(context).apply{settings.javaScriptEnabled=true;settings.domStorageEnabled=true;settings.allowFileAccess=false;settings.allowContentAccess=false;webViewClient=WebViewClient();loadUrl("https://www.bahtsulmasail.com/?m=1")}}
 val filteredRemoteItems'''
if needle not in s: raise SystemExit("Masail state marker missing")
s=s.replace(needle,replacement,1)
start=s.find('  Text("Dokumen terbaru',s.index("@Composable fun MasailScreen"))
if start<0: raise SystemExit("Masail subtitle marker missing")
line1=s.find("\n",start)
line2=s.find("\n",line1+1)
replacement='''  Text("Artikel, arsip musyawarah, dan rujukan Bahtsul Masail",fontSize=12.sp,color=Muted)
  Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)){
   FilterChip(selected=!showWebsite,onClick={showWebsite=false},label={Text("Arsip & Artikel")})
   FilterChip(selected=showWebsite,onClick={showWebsite=true},label={Text("BahtsulMasail.com")})
  }
  if(showWebsite){
   AndroidView(factory={referenceWebView},modifier=Modifier.weight(1f).fillMaxWidth())
   Text("Situs rujukan dibuka langsung di dalam aplikasi.",fontSize=10.sp,color=Muted)
  }else{
  Spacer(Modifier.height(8.dp))'''
s=s[:start]+replacement+s[line2:]
needle='''  }
 }
}
@Composable fun AssistantScreen'''
replacement='''  }
  }
 }
}
@Composable fun AssistantScreen'''
if needle not in s: raise SystemExit("Masail closing marker missing")
s=s.replace(needle,replacement,1)

old='''Column(Modifier.weight(1f)) { Text(o.optString("title"),fontWeight=FontWeight.Bold,color=Forest); Text(o.optString("question"),color=Ink,fontSize=13.sp); Text(o.optString("status"),color=Muted,fontSize=10.sp) }'''
new='''Column(Modifier.weight(1f)) { Text(o.optString("title"),fontWeight=FontWeight.Bold,color=Forest); Text(o.optString("question"),color=Ink,fontSize=13.sp); if(o.optString("answer").isNotBlank())Text(o.optString("answer"),color=Ink,fontSize=12.sp,maxLines=5); Text(o.optString("status"),color=Muted,fontSize=10.sp) }'''
if old not in s: raise SystemExit("Archive display marker missing")
s=s.replace(old,new,1)

main.write_text(s,encoding="utf-8")
build=Path("maromi-android/app/build.gradle.kts")
g=build.read_text(encoding="utf-8")
g=re.sub(r"versionCode\s*=\s*\d+","versionCode = 19",g,count=1)
g=re.sub(r'versionName\s*=\s*"[^"]+"','versionName = "1.10.6"',g,count=1)
build.write_text(g,encoding="utf-8")
print("Bahtsul Masail AI and embedded reference website patched")
