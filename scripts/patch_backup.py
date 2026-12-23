from pathlib import Path
p=Path('maromi-android/app/src/main/java/id/maromi/maktabah/MainActivity.kt')
s=p.read_text()
start=s.index(' val exportLauncher=rememberLauncherForActivityResult')
end=s.index('\n MaterialTheme(', start)
new=r''' val exportLauncher=rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/json")){uri:Uri?->
  if(uri!=null)try{
   val backupBooks=JSONArray(custom.toString())
   val dbFiles=JSONArray()
   for(i in 0 until backupBooks.length()){
    val book=backupBooks.optJSONObject(i)?:continue
    val path=book.optString("dbPath")
    if(path.isNotBlank()){
     val file=java.io.File(path)
     if(!file.isFile)throw IllegalStateException("Database kitab ${book.optString("title")} tidak ditemukan. Jangan lanjutkan sebelum kitab diperiksa.")
     dbFiles.put(JSONObject().put("id",book.optString("id")).put("name",file.name).put("data",android.util.Base64.encodeToString(file.readBytes(),android.util.Base64.NO_WRAP)))
    }
   }
   val backup=JSONObject().put("format","maktabah-al-maromi-backup").put("version",2).put("books",backupBooks).put("dbFiles",dbFiles).put("notes",JSONArray(notes.toString())).put("masail",JSONArray(masail.toString())).put("saved",JSONArray(saved.toList()))
   val output=ctx.contentResolver.openOutputStream(uri)?:throw IllegalStateException("Lokasi penyimpanan tidak dapat dibuka")
   output.bufferedWriter(Charsets.UTF_8).use{it.write(backup.toString())}
   message="Cadangan lengkap berhasil dibuat: ${backupBooks.length()} kitab, ${dbFiles.length()} database SQLite, ${notes.length()} catatan, dan ${masail.length()} arsip masalah. Simpan file cadangan di tempat aman."
  }catch(e:Exception){message="Cadangan gagal: ${e.message?:e.javaClass.simpleName}"}
 }
 val restoreLauncher=rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()){uri:Uri?->
  if(uri!=null)try{
   val raw=ctx.contentResolver.openInputStream(uri)?.bufferedReader(Charsets.UTF_8)?.use{it.readText()}?:throw IllegalStateException("File cadangan tidak dapat dibaca")
   val backup=JSONObject(raw)
   if(backup.optString("format")!="maktabah-al-maromi-backup")throw IllegalArgumentException("Format cadangan tidak dikenali")
   val newBooks=JSONArray(backup.optJSONArray("books")?.toString()?:"[]")
   val newNotes=JSONArray(backup.optJSONArray("notes")?.toString()?:"[]")
   val newMasail=JSONArray(backup.optJSONArray("masail")?.toString()?:"[]")
   val newSaved=backup.optJSONArray("saved")?:JSONArray()
   for(i in 0 until newBooks.length()){
    val b=newBooks.optJSONObject(i)?:throw IllegalArgumentException("Data kitab tidak valid")
    if(b.optString("title").isBlank())throw IllegalArgumentException("Judul kitab kosong")
   }
   val dbFiles=backup.optJSONArray("dbFiles")?:JSONArray()
   val dbDir=java.io.File(ctx.filesDir,"kitab_dbs").apply{mkdirs()}
   var restoredDbs=0
   for(i in 0 until dbFiles.length()){
    val item=dbFiles.optJSONObject(i)?:throw IllegalArgumentException("Data database cadangan tidak valid")
    val bookId=item.optString("id")
    val encoded=item.optString("data")
    if(bookId.isBlank()||encoded.isBlank())throw IllegalArgumentException("Isi database cadangan tidak lengkap")
    val bytes=android.util.Base64.decode(encoded,android.util.Base64.DEFAULT)
    if(bytes.size<16||!String(bytes.copyOfRange(0,15),Charsets.US_ASCII).startsWith("SQLite format 3"))throw IllegalArgumentException("Database kitab rusak atau bukan SQLite")
    val target=java.io.File(dbDir,"restored-${System.currentTimeMillis()}-$i.sqlite")
    target.writeBytes(bytes)
    val db=SQLiteDatabase.openDatabase(target.absolutePath,null,SQLiteDatabase.OPEN_READONLY)
    try{
     val tables=mutableSetOf<String>()
     db.rawQuery("SELECT name FROM sqlite_master WHERE type='table'",null).use{c->while(c.moveToNext())tables.add(c.getString(0))}
     if(!tables.containsAll(setOf("info","pages")))throw IllegalArgumentException("Struktur database kitab tidak dikenali")
    }finally{db.close()}
    var matched=false
    for(j in 0 until newBooks.length()){
     val b=newBooks.optJSONObject(j)?:continue
     if(b.optString("id")==bookId){b.put("dbPath",target.absolutePath);matched=true;break}
    }
    if(!matched){target.delete();throw IllegalArgumentException("Database tidak cocok dengan data kitab: $bookId")}
    restoredDbs++
   }
   for(i in 0 until newBooks.length()){
    val b=newBooks.optJSONObject(i)?:continue
    val path=b.optString("dbPath")
    if(path.isNotBlank()&&!java.io.File(path).isFile)throw IllegalArgumentException("Database kitab ${b.optString("title")} tidak ikut dalam file cadangan. Gunakan cadangan lengkap versi terbaru.")
   }
   val restoredSaved=mutableSetOf<String>()
   for(i in 0 until newSaved.length())newSaved.optString(i).takeIf{it.isNotBlank()}?.let{restoredSaved.add(it)}
   custom=newBooks;notes=newNotes;masail=newMasail;saved=restoredSaved
   saveArray(ctx,"books",custom);saveArray(ctx,"notes",notes);saveArray(ctx,"masail",masail);saveSet(ctx,"saved",saved)
   message="Pemulihan berhasil: ${custom.length()} kitab tambahan, $restoredDbs database SQLite, ${notes.length()} catatan, dan ${masail.length()} arsip masalah."
  }catch(e:Exception){message="Pemulihan gagal: ${e.message?:e.javaClass.simpleName}. Data lama tidak sengaja dihapus."}
 }'''
s=s[:start]+new+s[end:]
s=s.replace('Text("Ekspor cadangan JSON")','Text("Cadangkan Semua Data")')
s=s.replace('Text("Pulihkan cadangan JSON")','Text("Pulihkan Data Cadangan")')
s=s.replace('Text("Cadangan dan pemulihan data",fontWeight=FontWeight.Bold,color=Forest)','Text("Cadangkan dan Pulihkan Data",fontWeight=FontWeight.Bold,color=Forest)')
s=s.replace('Text("Versi 1.9.0",fontSize=11.sp,color=Muted)','Text("Versi 1.9.2",fontSize=11.sp,color=Muted)')
p.write_text(s)
build=Path('maromi-android/app/build.gradle.kts')
g=build.read_text().replace('versionCode = 10','versionCode = 11').replace('versionName = "1.9.1"','versionName = "1.9.2"')
build.write_text(g)


# Upgrade global search from book metadata filtering to asynchronous page-level full-text search.
main=Path("maromi-android/app/src/main/java/id/maromi/maktabah/MainActivity.kt")
s=main.read_text()
if "data class BookPageHit(" not in s:
    marker='data class Book(val id:String'
    i=s.find(marker)
    if i<0: raise SystemExit("Book model marker not found")
    s=s[:i]+'''data class BookPageHit(val book:Book,val pageIndex:Int,val pageLabel:String,val snippet:String)
private fun normalizeArabicSearch(value:String):String {
    val marks=Regex("[\\\\u064B-\\\\u065F\\\\u0670\\\\u06D6-\\\\u06ED]")
    return marks.replace(value,"").replace(Regex("[أإآٱ]"),"ا").replace("ى","ي").lowercase(java.util.Locale.ROOT)
}
private fun searchBookPages(books:List<Book>, rawQuery:String):List<BookPageHit> {
    val q=rawQuery.trim()
    if(q.isBlank()) return emptyList()
    val latin=q.lowercase(java.util.Locale.ROOT).replace("’","'")
    val terms=when(latin) {
        "ijma","ijma'","ijmak","ijma’" -> listOf("إجماع","الاجماع","الإجماع","اجماع")
        "qiyas","qiyās" -> listOf("قياس","القياس")
        "quran","qur'an","alquran","al-qur'an" -> listOf("قرآن","القرآن")
        "hadis","hadits","hadith" -> listOf("حديث","الحديث","أحاديث")
        else -> listOf(q)
    }.map{normalizeArabicSearch(it)}
    val hits=mutableListOf<BookPageHit>()
    for(book in books) {
        if(book.dbPath.isNotBlank()) {
            try {
                val db=SQLiteDatabase.openDatabase(book.dbPath,null,SQLiteDatabase.OPEN_READONLY)
                try {
                    db.rawQuery("SELECT partnumber,pagenumber,page FROM pages ORDER BY partnumber,pagenumber,id",null).use { c ->
                        var index=0
                        while(c.moveToNext()) {
                            val plain=Html.fromHtml(c.getString(2).orEmpty(),Html.FROM_HTML_MODE_LEGACY).toString()
                            val normalized=normalizeArabicSearch(plain)
                            val found=terms.firstOrNull{it.isNotBlank() && normalized.contains(it)}
                            if(found!=null) {
                                val pos=normalized.indexOf(found).coerceAtLeast(0)
                                val start=(pos-90).coerceAtLeast(0)
                                val end=(pos+found.length+130).coerceAtMost(plain.length)
                                val safeStart=start.coerceAtMost(plain.length)
                                val snippet=plain.substring(safeStart,end.coerceAtLeast(safeStart)).replace(Regex("\\\\s+")," ").trim()
                                val part=c.getString(0).orEmpty()
                                val page=c.getString(1).orEmpty()
                                val label=if(part.isNotBlank() && part!="0") "Juzuk $part · Halaman $page" else "Halaman $page"
                                hits.add(BookPageHit(book,index,label,snippet))
                            }
                            index++
                        }
                    }
                } finally { db.close() }
            } catch(_:Exception) { }
        } else {
            val body=listOf(book.excerpt,book.translation,book.description,book.explanation).joinToString("\\n")
            val normalized=normalizeArabicSearch(body)
            val found=terms.firstOrNull{it.isNotBlank()&&normalized.contains(it)}
            if(found!=null) hits.add(BookPageHit(book,0,"Halaman 1",body.take(220)))
        }
    }
    return hits
}

'''+s[i:]
start=s.find(" fun bookContainsQuery(book:Book, rawQuery:String):Boolean {")
end=s.find("\\n val filtered=remember",start)
if start>=0 and end>start: s=s[:start]+s[end:]
s=s.replace('val filtered=remember(books,category,query){books.filter{(category=="Semua"||it.category==category)&&(query.isBlank()||bookContainsQuery(it,query))}}',
'''val filtered=remember(books,category){books.filter{category=="Semua"||it.category==category}}''')
s=s.replace('var page by remember{mutableStateOf("Beranda")};var selected by remember{mutableStateOf<Book?>(null)}',
'''var page by remember{mutableStateOf("Beranda")};var selected by remember{mutableStateOf<Book?>(null)};var selectedPage by remember{mutableIntStateOf(0)}''')
s=s.replace('},{selected=null},Modifier.padding(p))','},{selected=null},Modifier.padding(p),selectedPage)')
s=s.replace('"Cari"->SearchScreen(query,{query=it},filtered,{selected=it},Modifier.padding(p))',
''' "Cari"->SearchScreen(query,{query=it},books,{book,pageIndex->selectedPage=pageIndex;selected=book},Modifier.padding(p))''')
old='''@Composable fun SearchScreen(query:String,onQuery:(String)->Unit,results:List<Book>,open:(Book)->Unit,m:Modifier=Modifier){Column(m.fillMaxSize().padding(18.dp)){Text("Pencarian Turats",fontSize=25.sp,fontWeight=FontWeight.Bold,color=Forest);Text("Cari judul, pengarang, kategori, atau teks ibarah.",fontSize=12.sp,color=Muted);Spacer(Modifier.height(12.dp));OutlinedTextField(query,onQuery,Modifier.fillMaxWidth(),singleLine=true,placeholder={Text("Ketik kata kunci Arab / Indonesia…")},leadingIcon={Icon(Icons.Default.Search,null)},shape=RoundedCornerShape(15.dp));Spacer(Modifier.height(12.dp));Text("\${results.size} hasil",fontSize=12.sp,color=Muted);BookList(results,open,Modifier.weight(1f))}}'''
new='''@Composable fun SearchScreen(query:String,onQuery:(String)->Unit,books:List<Book>,open:(Book,Int)->Unit,m:Modifier=Modifier){
 var hits by remember { mutableStateOf<List<BookPageHit>>(emptyList()) }
 var searching by remember { mutableStateOf(false) }
 LaunchedEffect(query,books) {
  if(query.isBlank()) { hits=emptyList(); searching=false }
  else {
   searching=true
   kotlinx.coroutines.delay(300)
   val term=query
   val result=withContext(Dispatchers.IO){searchBookPages(books,term)}
   if(term==query) hits=result
   searching=false
  }
 }
 Column(m.fillMaxSize().padding(18.dp)){
  Text("Pencarian Turats",fontSize=25.sp,fontWeight=FontWeight.Bold,color=Forest)
  Text("Cari kata di seluruh isi kitab, bukan hanya judul.",fontSize=12.sp,color=Muted)
  Spacer(Modifier.height(12.dp))
  OutlinedTextField(query,onQuery,Modifier.fillMaxWidth(),singleLine=true,placeholder={Text("Contoh: ijma, إجماع, wudhu…")},leadingIcon={Icon(Icons.Default.Search,null)},shape=RoundedCornerShape(15.dp))
  Spacer(Modifier.height(10.dp))
  when {
   query.isBlank() -> EmptyState("Cari isi kitab","Masukkan kata Arab atau Indonesia untuk mencari seluruh halaman kitab.")
   searching -> Row(Modifier.fillMaxWidth().padding(12.dp),verticalAlignment=Alignment.CenterVertically){CircularProgressIndicator(Modifier.size(20.dp),strokeWidth=2.dp);Spacer(Modifier.width(10.dp));Text("Sedang mencari seluruh kitab…",fontSize=12.sp,color=Muted)}
   hits.isEmpty() -> EmptyState("Tidak ditemukan","Coba ejaan Arab, kata Indonesia, atau istilah lain.")
   else -> Text("\${hits.size} halaman ditemukan",fontSize=12.sp,color=Muted)
  }
  LazyColumn(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(8.dp),contentPadding=PaddingValues(bottom=18.dp)){
   items(hits){hit->
    Card(Modifier.fillMaxWidth().clickable{open(hit.book,hit.pageIndex)},colors=CardDefaults.cardColors(containerColor=White),shape=RoundedCornerShape(14.dp)){
     Column(Modifier.padding(12.dp)){
      Text(hit.book.title,fontWeight=FontWeight.Bold,color=Forest)
      Text(hit.pageLabel,fontSize=11.sp,color=Gold)
      Spacer(Modifier.height(4.dp))
      Text(hit.snippet,fontSize=13.sp,color=Ink,maxLines=4,lineHeight=19.sp)
     }
    }
   }
  }
 }
}'''
if old not in s: raise SystemExit("SearchScreen source pattern not found")
s=s.replace(old,new)
s=s.replace('onBack:()->Unit,m:Modifier=Modifier){\\n val context=LocalContext.current\\n val pages=remember',
            'onBack:()->Unit,m:Modifier=Modifier,initialPage:Int=0){\\n val context=LocalContext.current\\n val pages=remember')
s=s.replace('var pageIndex by remember(b.id){mutableIntStateOf(0)}',
            'var pageIndex by remember(b.id){mutableIntStateOf(initialPage.coerceAtLeast(0))}')
main.write_text(s)

# Increment app version after the page-search feature is added.
build=Path("maromi-android/app/build.gradle.kts")
v=build.read_text()
if 'versionName = "1.9.2"' not in v: raise SystemExit("Expected version 1.9.2 after backup patch")
v=v.replace("versionCode = 11","versionCode = 12").replace('versionName = "1.9.2"','versionName = "1.9.3"')
build.write_text(v)
