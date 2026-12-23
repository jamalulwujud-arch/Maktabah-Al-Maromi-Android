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
