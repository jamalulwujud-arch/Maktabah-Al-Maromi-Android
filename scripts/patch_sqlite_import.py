from pathlib import Path
p=Path("maromi-android/app/src/main/java/id/maromi/maktabah/MainActivity.kt")
s=p.read_text()
# SQLite and Jet/BOOK formats are handled separately; this patch adds the validated SQLite reader.
s=s.replace('import android.net.Uri\n','import android.net.Uri\nimport android.database.sqlite.SQLiteDatabase\nimport android.text.Html\nimport android.provider.OpenableColumns\n')
s=s.replace('val source:String="Contoh materi pengantar")','val source:String="Contoh materi pengantar",val dbPath:String="")')
s=s.replace('o.optString("explanation"),"Kitab tambahan")','o.optString("explanation"),"Kitab tambahan",o.optString("dbPath"))')
old=''' val importLauncher=rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()){uri:Uri?->if(uri!=null)try{val raw=ctx.contentResolver.openInputStream(uri)?.bufferedReader()?.use{it.readText()}?:"";val obj=JSONObject(raw);val arr=if(obj.has("books"))obj.getJSONArray("books")else JSONArray().put(obj);var added=0;for(i in 0 until arr.length()){val item=arr.getJSONObject(i);if(item.optString("title").isBlank()||item.optString("excerpt").isBlank())continue;item.put("id",item.optString("id").ifBlank{"custom-${System.currentTimeMillis()}-$i"});custom.put(item);added++};saveArray(ctx,"books",custom);message="$added kitab berhasil diimpor."}catch(_:Exception){message="Format berkas tidak sesuai. Periksa panduan impor."}}'''
new=''' val importLauncher=rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()){uri:Uri?->if(uri!=null)try{
  val displayName=ctx.contentResolver.query(uri,arrayOf(OpenableColumns.DISPLAY_NAME),null,null,null)?.use{c->if(c.moveToFirst())c.getString(0) else ""}.orEmpty()
  val ext=displayName.substringAfterLast('.',"").lowercase()
  if(ext=="sqlite"||ext=="db"){
   val dir=java.io.File(ctx.filesDir,"kitab_dbs").apply{mkdirs()}
   val id="sqlite-${System.currentTimeMillis()}"
   val target=java.io.File(dir,"$id.$ext")
   ctx.contentResolver.openInputStream(uri)?.use{input->target.outputStream().use{output->input.copyTo(output)}}?:throw IllegalArgumentException("Berkas tidak dapat dibaca")
   try {
    val db=SQLiteDatabase.openDatabase(target.absolutePath,null,SQLiteDatabase.OPEN_READONLY)
    try {
     val tables=mutableSetOf<String>()
     db.rawQuery("SELECT name FROM sqlite_master WHERE type='table'",null).use{c->while(c.moveToNext())tables.add(c.getString(0))}
     if(!tables.containsAll(setOf("info","pages")))throw IllegalArgumentException("Database bukan format kitab SQLite yang didukung (tabel info/pages tidak ditemukan)")
     fun info(key:String):String=db.rawQuery("SELECT value FROM info WHERE name=?",arrayOf(key)).use{c->if(c.moveToFirst())c.getString(0).orEmpty() else ""}
     val title=info("booktitle").ifBlank{displayName.substringBeforeLast('.').ifBlank{"Kitab SQLite"}}
     val card=info("bookcard")
     val author=Regex("(?m)^المؤلف:\\\\s*(.+)$").find(card)?.groupValues?.get(1)?.trim().orEmpty()
     val first=db.rawQuery("SELECT page FROM pages ORDER BY partnumber,pagenumber,id LIMIT 1",null).use{c->if(c.moveToFirst())Html.fromHtml(c.getString(0).orEmpty(),Html.FROM_HTML_MODE_LEGACY).toString().trim() else ""}
     val count=db.rawQuery("SELECT COUNT(*) FROM pages",null).use{c->if(c.moveToFirst())c.getInt(0) else 0}
     if(count==0||first.isBlank())throw IllegalArgumentException("Database tidak berisi halaman kitab")
     custom=JSONArray(custom.toString()).put(JSONObject().put("id",id).put("title",title).put("arabicTitle",title).put("author",author).put("category","Lainnya").put("description",card.take(1500)).put("excerpt",first).put("translation","").put("explanation","Kitab SQLite • $count halaman").put("dbPath",target.absolutePath))
     saveArray(ctx,"books",custom)
     message="Kitab $title berhasil diimpor ($count halaman)."
    } finally { db.close() }
   } catch(e:Exception) { target.delete(); throw e }
  } else if(ext=="json") {
   val raw=ctx.contentResolver.openInputStream(uri)?.bufferedReader()?.use{it.readText()}?:""
   val obj=JSONObject(raw);val arr=if(obj.has("books"))obj.getJSONArray("books")else JSONArray().put(obj);var added=0
   for(i in 0 until arr.length()){val item=arr.getJSONObject(i);if(item.optString("title").isBlank()||item.optString("excerpt").isBlank())continue;item.put("id",item.optString("id").ifBlank{"custom-${System.currentTimeMillis()}-$i"});custom.put(item);added++}
   custom=JSONArray(custom.toString());saveArray(ctx,"books",custom);message="$added kitab berhasil diimpor dari JSON."
  } else throw IllegalArgumentException("Format .$ext belum didukung. Pilih berkas .sqlite, .db, atau .json.")
 }catch(e:Exception){message="Impor gagal: ${e.message?:e.javaClass.simpleName}"}}'''
if old not in s: raise SystemExit("Pola impor lama tidak ditemukan; build dihentikan agar sumber tidak rusak.")
s=s.replace(old,new)
# Force Compose state refresh after persistence; this also reloads the saved JSON array.
s=s.replace('saveArray(ctx,"books",custom)\\n     message=', 'saveArray(ctx,"books",custom)\\n     custom=JSONArray(custom.toString())\\n     message=')
s=s.replace('custom=JSONArray(custom.toString());saveArray(ctx,"books",custom);message=', 'custom=JSONArray(custom.toString());saveArray(ctx,"books",custom);custom=JSONArray(custom.toString());message=')
# Fail the build if generated importer does not assign the observable state.
if 'custom=JSONArray(custom.toString()).put(JSONObject().put("id",id)' not in s:
    raise SystemExit("SQLite import state assignment missing from generated source")
s=s.replace('importLauncher.launch(arrayOf("application/json","*/*"))','importLauncher.launch(arrayOf("*/*"))')
oldpages=''' val pages=remember(b.id,b.excerpt){b.excerpt.split("\\u000C").ifEmpty{listOf(b.excerpt)}}'''
newpages=''' val pages=remember(b.id,b.excerpt,b.dbPath){
  if(b.dbPath.isNotBlank()) try {
   val db=SQLiteDatabase.openDatabase(b.dbPath,null,SQLiteDatabase.OPEN_READONLY)
   try { val result=mutableListOf<String>(); db.rawQuery("SELECT page FROM pages ORDER BY partnumber,pagenumber,id",null).use{c->while(c.moveToNext()){result.add(Html.fromHtml(c.getString(0).orEmpty(),Html.FROM_HTML_MODE_LEGACY).toString().trim())}}; result.ifEmpty{listOf(b.excerpt)} } finally { db.close() }
  } catch(e:Exception) { listOf("Gagal membaca kitab SQLite: ${e.message?:e.javaClass.simpleName}") }
  else b.excerpt.split("\\u000C").ifEmpty{listOf(b.excerpt)}
 }'''
if oldpages not in s: raise SystemExit("Pola halaman pembaca tidak ditemukan; build dihentikan.")
s=s.replace(oldpages,newpages)

# Search imported SQLite book bodies from the global Search screen, not only metadata.
oldsearch=''' val filtered=books.filter{(category=="Semua"||it.category==category)&&(query.isBlank()||listOf(it.title,it.arabicTitle,it.author,it.category,it.excerpt,it.translation).any{s->s.contains(query,true)})}'''
newsearch=''' fun bookContainsQuery(book:Book, rawQuery:String):Boolean {
  val q=rawQuery.trim().lowercase()
  if(q.isBlank()) return true
  if(listOf(book.title,book.arabicTitle,book.author,book.category,book.excerpt,book.translation,book.description).any{it.contains(q,true)}) return true
  if(book.dbPath.isBlank()) return false
  val terms=when(q.replace("’","'")) {
   "ijma","ijma'","ijmak","ijma’" -> listOf("إجماع","الاجماع","الإجماع","اجماع")
   "qiyas","qiyās" -> listOf("قياس","القياس")
   "quran","qur'an","alquran","al-qur'an" -> listOf("قرآن","القرآن")
   "hadis","hadits","hadith" -> listOf("حديث","الحديث","أحاديث")
   else -> listOf(rawQuery.trim())
  }
  return try {
   val db=SQLiteDatabase.openDatabase(book.dbPath,null,SQLiteDatabase.OPEN_READONLY)
   try {
    var found=false
    db.rawQuery("SELECT page FROM pages",null).use{c->
     while(!found && c.moveToNext()){
      val plain=Html.fromHtml(c.getString(0).orEmpty(),Html.FROM_HTML_MODE_LEGACY).toString()
      found=terms.any{plain.contains(it,true)}
     }
    }
    found
   } finally { db.close() }
  } catch(_:Exception) { false }
 }
 val filtered=remember(books,category,query){books.filter{(category=="Semua"||it.category==category)&&(query.isBlank()||bookContainsQuery(it,query))}}'''
if oldsearch not in s: raise SystemExit("Global search source pattern not found; refusing to alter build patch.")
s=s.replace(oldsearch,newsearch)

# Preserve TOC navigation already in the reader patch; increment version for safe in-place update.
s=s.replace("versionCode = 9","versionCode = 10").replace('versionName = "1.9.0"','versionName = "1.9.1"')
p.write_text(s)
