from pathlib import Path
import re
p=Path("maromi-android/app/src/main/java/id/maromi/maktabah/MainActivity.kt")
s=p.read_text()
if "private fun saveAiSecret" in s: raise SystemExit("already patched")
s=s.replace("import kotlinx.coroutines.withContext\n","import kotlinx.coroutines.withContext\nimport kotlinx.coroutines.launch\n")
s=s.replace("import android.os.Bundle\n","""import android.os.Bundle
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import java.security.KeyStore
""")
i=s.find("data class Book(val id:String")
if i<0: raise SystemExit("Book model missing")
helpers=r'''private const val AI_ALIAS="maromi_ai_key_v1"
private const val AI_PREF="maromi_ai_secure"
private fun aiSecretKey():SecretKey {
 val ks=KeyStore.getInstance("AndroidKeyStore").apply{load(null)}
 (ks.getKey(AI_ALIAS,null) as? SecretKey)?.let{return it}
 val kg=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore")
 kg.init(KeyGenParameterSpec.Builder(AI_ALIAS,KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
 return kg.generateKey()
}
private fun saveAiSecret(c:Context,key:String) {
 if(key.isBlank()){c.getSharedPreferences(AI_PREF,0).edit().remove("key").apply();return}
 val cipher=Cipher.getInstance("AES/GCM/NoPadding").apply{init(Cipher.ENCRYPT_MODE,aiSecretKey())}
 val data=cipher.doFinal(key.toByteArray(Charsets.UTF_8))
 c.getSharedPreferences(AI_PREF,0).edit().putString("iv",Base64.encodeToString(cipher.iv,Base64.NO_WRAP)).putString("key",Base64.encodeToString(data,Base64.NO_WRAP)).apply()
}
private fun readAiSecret(c:Context):String {
 val p=c.getSharedPreferences(AI_PREF,0);val raw=p.getString("key",null)?:return ""
 val iv=Base64.decode(p.getString("iv","")?:"",Base64.NO_WRAP)
 val cipher=Cipher.getInstance("AES/GCM/NoPadding").apply{init(Cipher.DECRYPT_MODE,aiSecretKey(),GCMParameterSpec(128,iv))}
 return String(cipher.doFinal(Base64.decode(raw,Base64.NO_WRAP)),Charsets.UTF_8)
}
private fun saveAiPage(c:Context,id:String,page:Int,data:JSONObject){c.getSharedPreferences("maromi_ai_pages",0).edit().putString(id+"_"+page,data.toString()).apply()}
private fun readAiPage(c:Context,id:String,page:Int):JSONObject {
 val raw=c.getSharedPreferences("maromi_ai_pages",0).getString(id+"_"+page,null)?:return JSONObject()
 return try{JSONObject(raw)}catch(_:Exception){JSONObject()}
}
private fun findReferencePassages(books:List<Book>,currentId:String,source:String):String {
 val terms=Regex("[\\u0621-\\u064A]{4,}").findAll(source).map{it.value}.distinct().take(10).toList()
 if(terms.isEmpty())return ""
 val found=mutableListOf<Triple<Int,String,String>>()
 for(b in books.filter{it.id!=currentId}.take(80)){
  if(b.dbPath.isNotBlank())try{
   val db=SQLiteDatabase.openDatabase(b.dbPath,null,SQLiteDatabase.OPEN_READONLY)
   try{db.rawQuery("SELECT partnumber,pagenumber,page FROM pages ORDER BY partnumber,pagenumber,id",null).use{c->while(c.moveToNext()){
    val body=Html.fromHtml(c.getString(2).orEmpty(),Html.FROM_HTML_MODE_LEGACY).toString()
    val score=terms.count{body.contains(it)}
    if(score>=2)found.add(Triple(score,b.title+" · juz "+c.getString(0)+" · halaman "+c.getString(1),body.take(850)))
   }}}finally{db.close()}
  }catch(_:Exception){}
  else {val score=terms.count{b.excerpt.contains(it)};if(score>=2)found.add(Triple(score,b.title+" · cuplikan",b.excerpt.take(850)))}
 }
 return found.sortedByDescending{it.first}.take(3).joinToString("\n\n"){ "RUJUKAN: "+it.second+"\n"+it.third }
}
private fun requestAi(text:String,task:String,key:String,model:String,refs:String):String {
 require(key.isNotBlank()){"API key belum diatur."};require(text.isNotBlank()){"Teks kitab kosong."}
 val instruction=when(task){
  "harakat"->"Tambahkan harakat Arab dengan cermat. Pertahankan seluruh kata, urutan, tanda baca. Jangan terjemahkan atau menambah teks. Tandai bagian meragukan dan jangan menebak. Keluarkan teks Arab saja."
  "translation"->"Terjemahkan ibarah Arab berikut ke bahasa Indonesia secara akurat sesuai konteks ilmu. Jangan menambah hukum atau informasi yang tidak ada. Keluarkan terjemahan saja."
  else->"Jelaskan ibarah dalam bahasa Indonesia: makna global, uraian frasa, istilah, konteks, faedah. Gunakan bahan rujukan kitab yang disertakan secara hati-hati. Sebut nama kitab/halaman hanya jika benar tercantum. Jangan mengarang kutipan atau pendapat ulama. Jika rujukan tidak cukup, nyatakan. Jangan keluarkan fatwa final."
 }
 val conn=URL("https://api.openai.com/v1/chat/completions").openConnection() as HttpURLConnection
 try{
  conn.requestMethod="POST";conn.connectTimeout=20000;conn.readTimeout=90000;conn.doOutput=true
  conn.setRequestProperty("Authorization","Bearer "+key);conn.setRequestProperty("Content-Type","application/json; charset=utf-8")
  val prompt=instruction+(if(refs.isBlank())"" else "\n\nBAHAN RUJUKAN KITAB IMPOR:\n"+refs)+"\n\nTEKS ASLI:\n"+text
  val body=JSONObject().put("model",model.ifBlank{"gpt-4o-mini"}).put("temperature",0.2).put("messages",JSONArray().put(JSONObject().put("role","system").put("content","Asisten kajian turats Arab yang teliti. Jangan mengarang sumber atau hukum. Nyatakan ketidakpastian.")).put(JSONObject().put("role","user").put("content",prompt))).toString()
  conn.outputStream.use{it.write(body.toByteArray(Charsets.UTF_8))}
  val code=conn.responseCode;val stream=if(code in 200..299)conn.inputStream else conn.errorStream
  val raw=stream?.bufferedReader(Charsets.UTF_8)?.use{it.readText()}.orEmpty()
  if(code !in 200..299){val msg=try{JSONObject(raw).optJSONObject("error")?.optString("message")?:raw.take(200)}catch(_:Exception){raw.take(200)};throw IllegalStateException("AI HTTP "+code+": "+msg)}
  val result=JSONObject(raw).optJSONArray("choices")?.optJSONObject(0)?.optJSONObject("message")?.optString("content").orEmpty()
  if(result.isBlank())throw IllegalStateException("AI tidak mengembalikan teks.")
  return result.trim()
 }finally{conn.disconnect()}
}

'''
s=s[:i]+helpers+s[i:]
s=s.replace("},{selected=null},Modifier.padding(p),selectedPage)","},{selected=null},Modifier.padding(p),selectedPage,books)")
s=s.replace("m:Modifier=Modifier,initialPage:Int=0){\n val context=LocalContext.current","m:Modifier=Modifier,initialPage:Int=0,allBooks:List<Book> = listOf(b)){\n val context=LocalContext.current")
needle='  Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())){'
controls=r'''  var aiPage by remember(b.id,pageIndex){mutableStateOf(readAiPage(context,b.id,pageIndex))}
  var aiBusy by remember{mutableStateOf(false)}
  var aiStatus by remember{mutableStateOf("")}
  var aiSettings by remember{mutableStateOf(false)}
  var apiKeyInput by remember{mutableStateOf("")}
  var modelInput by remember{mutableStateOf(context.getSharedPreferences(AI_PREF,0).getString("model","gpt-4o-mini")?:"gpt-4o-mini")}
  val scope=rememberCoroutineScope()
  fun runAi(task:String){
   val key=try{readAiSecret(context)}catch(_:Exception){""}
   if(key.isBlank()){aiSettings=true;aiStatus="Masukkan API key terlebih dahulu.";return}
   aiBusy=true;aiStatus="Memproses halaman kitab…"
   scope.launch{
    try{
     val refs=if(task=="explanation")withContext(Dispatchers.IO){findReferencePassages(allBooks,b.id,pages[pageIndex])}else ""
     val result=withContext(Dispatchers.IO){requestAi(pages[pageIndex],task,key,modelInput,refs)}
     aiPage=JSONObject(aiPage.toString()).put(task,result).put("generatedAt",System.currentTimeMillis()).put("model",modelInput).put("aiGenerated",true)
     saveAiPage(context,b.id,pageIndex,aiPage);aiStatus="Hasil AI tersimpan untuk halaman "+(pageIndex+1)+"."
    }catch(e:Exception){aiStatus="Gagal: "+(e.message?:e.javaClass.simpleName)}
    finally{aiBusy=false}
   }
  }
  if(aiSettings)AlertDialog(onDismissRequest={aiSettings=false},title={Text("Pengaturan AI Kitab")},text={Column(verticalArrangement=Arrangement.spacedBy(8.dp)){
   Text("Masukkan OpenAI API key. Kunci disimpan terenkripsi dengan Android Keystore pada HP ini.",fontSize=12.sp)
   OutlinedTextField(apiKeyInput,{apiKeyInput=it},label={Text("API key")},singleLine=true)
   OutlinedTextField(modelInput,{modelInput=it},label={Text("Model AI")},singleLine=true)
   Text("Contoh model: gpt-4o-mini. Biaya API terpisah; langganan ChatGPT tidak otomatis menyediakan API key.",fontSize=11.sp,color=Muted)
  }},confirmButton={TextButton(onClick={try{if(apiKeyInput.isNotBlank())saveAiSecret(context,apiKeyInput);context.getSharedPreferences(AI_PREF,0).edit().putString("model",modelInput.trim().ifBlank{"gpt-4o-mini"}).apply();apiKeyInput="";aiSettings=false;aiStatus="Pengaturan AI tersimpan."}catch(e:Exception){aiStatus="Gagal menyimpan: "+e.message}}){Text("Simpan")}},dismissButton={TextButton(onClick={aiSettings=false}){Text("Batal")}})
  Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(5.dp)){
   OutlinedButton(onClick={runAi("harakat")},enabled=!aiBusy,modifier=Modifier.weight(1f),contentPadding=PaddingValues(horizontal=3.dp)){Text("AI Harakat",fontSize=10.sp)}
   OutlinedButton(onClick={runAi("translation")},enabled=!aiBusy,modifier=Modifier.weight(1f),contentPadding=PaddingValues(horizontal=3.dp)){Text("AI Terjemah",fontSize=10.sp)}
   OutlinedButton(onClick={runAi("explanation")},enabled=!aiBusy,modifier=Modifier.weight(1f),contentPadding=PaddingValues(horizontal=3.dp)){Text("AI Syarah",fontSize=10.sp)}
   IconButton(onClick={aiSettings=true}){Icon(Icons.Default.Settings,"Pengaturan AI",tint=Forest)}
  }
  if(aiBusy)LinearProgressIndicator(Modifier.fillMaxWidth())
  if(aiStatus.isNotBlank())Text(aiStatus,fontSize=11.sp,color=Muted,modifier=Modifier.padding(vertical=3.dp))
'''
if needle not in s: raise SystemExit("Reader layout marker missing")
s=s.replace(needle,controls+needle,1)
s=s.replace('Text(b.translation,color=Ink,lineHeight=23.sp)','Text(aiPage.optString("translation").ifBlank{"Belum tersedia. Tekan AI Terjemah."},color=Ink,lineHeight=23.sp)',1)
s=s.replace('Text(b.explanation,color=Ink,lineHeight=23.sp)','Text(aiPage.optString("explanation").ifBlank{"Belum tersedia. Tekan AI Syarah untuk penjelasan dan pencarian rujukan kitab lain."},color=Ink,lineHeight=23.sp)',1)
s=s.replace('Text("Sumber: '+chr(36)+'{b.source}",fontSize=10.sp,color=Muted)','Text("Sumber: "+b.source+" · Hasil AI perlu ditelaah.",fontSize=10.sp,color=Muted)',1)
s=s.replace('Text(aiPage.optString("translation")','Text("Teks berharakat (hasil AI)",fontWeight=FontWeight.Bold,color=Forest)\n     Text(aiPage.optString("harakat").ifBlank{"Belum tersedia. Tekan AI Harakat."},color=Ink,textAlign=TextAlign.End,fontFamily=ArabicFontFamily)\n     Spacer(Modifier.height(16.dp));Text("Terjemah Indonesia (hasil AI)",fontWeight=FontWeight.Bold,color=Forest)\n     Text(aiPage.optString("translation")',1)
s=s.replace('Text("Harakat otomatis, terjemah AI, dan i\\'rab otomatis belum aktif pada versi offline ini.",fontSize=12.sp,color=Ink,lineHeight=18.sp)','Text("AI memerlukan internet dan API key dengan biaya terpisah. Hasil disimpan per halaman dan perlu ditelaah.",fontSize=12.sp,color=Ink,lineHeight=18.sp)')
p.write_text(s)
g=Path("maromi-android/app/build.gradle.kts");v=g.read_text()
v=re.sub(r"versionCode\\s*=\\s*\\d+","versionCode = 13",v,count=1)
v=re.sub(r'versionName\\s*=\\s*"[^"]+"','versionName = "1.10.0"',v,count=1)
g.write_text(v)
print("AI page features patched")
