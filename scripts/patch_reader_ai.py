from pathlib import Path
import re

root=Path("maromi-android")
main=root/"app/src/main/java/id/maromi/maktabah/MainActivity.kt"
s=main.read_text(encoding="utf-8")

def once(old,new,label):
    global s
    if old not in s:
        raise SystemExit("Patch gagal: pola tidak ditemukan: "+label)
    s=s.replace(old,new,1)

# Imports for the on-device translator and the WebView-hosted ONNX tashkeel model.
once("import android.net.Uri\n",
     "import android.net.Uri\nimport android.webkit.WebView\nimport android.webkit.WebViewClient\nimport android.webkit.WebChromeClient\nimport android.webkit.JavascriptInterface\n", "webview imports")
once("import androidx.compose.ui.text.font.FontWeight\n",
     "import androidx.compose.ui.text.font.FontWeight\nimport androidx.compose.ui.viewinterop.AndroidView\n", "AndroidView import")
once("import org.json.JSONObject\n",
     "import org.json.JSONObject\nimport kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.launch\nimport kotlinx.coroutines.withContext\nimport com.google.mlkit.nl.translate.TranslateLanguage\nimport com.google.mlkit.nl.translate.Translation\nimport com.google.mlkit.nl.translate.TranslatorOptions\nimport com.google.mlkit.common.model.DownloadConditions\nimport com.google.android.gms.tasks.Tasks\n", "ML Kit imports")

# The base project may already import coroutine classes. Remove duplicate import
# declarations before Kotlin compilation; duplicate short names are a hard error.
_seen_imports=set()
_clean_lines=[]
for _line in s.splitlines():
    if _line.startswith("import "):
        if _line in _seen_imports:
            continue
        _seen_imports.add(_line)
    _clean_lines.append(_line)
s="\n".join(_clean_lines)+"\n"

# Add translator and cached on-device diacritizer to ReaderScreen after page state.
once(''' var pageIndex by remember(b.id){mutableIntStateOf(initialPage.coerceAtLeast(0))}
 var findText by remember(b.id){mutableStateOf("")}''',
''' var pageIndex by remember(b.id){mutableIntStateOf(initialPage.coerceAtLeast(0))}
 var findText by remember(b.id){mutableStateOf("")}
 var vocalized by remember(b.id,pageIndex){mutableStateOf("")}
 var translated by remember(b.id,pageIndex){mutableStateOf("")}
 var aiBusy by remember { mutableStateOf(false) }
 var aiError by remember { mutableStateOf("") }
 var harakatReady by remember { mutableStateOf(false) }
 val scope=rememberCoroutineScope()
 val prefs=context.getSharedPreferences("page_ai_cache",Context.MODE_PRIVATE)
 val pageKey=b.id+"_"+pageIndex
 var activePageKey by remember { mutableStateOf(pageKey) }
 LaunchedEffect(pageKey) {
  activePageKey=pageKey
  vocalized=prefs.getString("harakat_"+pageKey,"").orEmpty()
  translated=prefs.getString("translation_"+pageKey,"").orEmpty()
  aiError=""
 }
 val harakatWebView=remember {
  WebView(context).apply {
   settings.javaScriptEnabled=true
   settings.domStorageEnabled=true
   settings.allowFileAccess=false
   settings.allowContentAccess=false
   webViewClient=WebViewClient()
   addJavascriptInterface(object {
    @JavascriptInterface fun onResult(value:String, resultPageKey:String) {
     android.os.Handler(android.os.Looper.getMainLooper()).post {
      prefs.edit().putString("harakat_"+resultPageKey,value).apply()
      if(activePageKey==resultPageKey) vocalized=value
      aiBusy=false
      aiError=""
     }
    }
    @JavascriptInterface fun onError(value:String, resultPageKey:String) {
     android.os.Handler(android.os.Looper.getMainLooper()).post { aiBusy=false; aiError=value.take(300) }
    }
    @JavascriptInterface fun onReady() {
     android.os.Handler(android.os.Looper.getMainLooper()).post { harakatReady=true; aiError="" }
    }
   },"AndroidBridge")
   loadDataWithBaseURL("https://huggingface.co","""
<!doctype html><html><head><meta charset="utf-8"></head><body><script type="module">
let ort=null;
let session=null, config=null, loading=null;
const base='https://huggingface.co/ichkil/ichkil/resolve/v0.3.0/';
const combos=['','','َ','ُ','ِ','ْ','ّ','َّ','ُّ','ِّ','ً','ٌ','ٍ','ًّ','ٌّ','ٍّ'];
function normalize(t){return t.normalize('NFC').replace(/ٱ/g,'ا').replace(/ی/g,'ي').replace(/ک/g,'ك').replace(/ہ/g,'ه').replace(/[\u200B-\u200F\uFEFF]/g,'').replace(/\s+/g,' ').trim();}
function strip(t){return normalize(t).replace(/[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]/g,'').replace(/ـ/g,'');}
async function init(){
 if(session)return;
 if(loading)return loading;
 loading=(async()=>{
  if(!ort){ort=await import('https://cdn.jsdelivr.net/npm/onnxruntime-web@1.20.1/dist/ort.min.mjs');ort.env.wasm.wasmPaths='https://cdn.jsdelivr.net/npm/onnxruntime-web@1.20.1/dist/';}
  const c=await fetch(base+'config.json'); if(!c.ok)throw Error('Tidak dapat mengunduh konfigurasi model harakat.');
  config=await c.json();
  const m=await fetch(base+'model.onnx'); if(!m.ok)throw Error('Tidak dapat mengunduh model harakat.');
  const bytes=await m.arrayBuffer();
  const digest=await crypto.subtle.digest('SHA-256',bytes);
  const actual=Array.from(new Uint8Array(digest)).map(x=>x.toString(16).padStart(2,'0')).join('');
  if(actual!=='9779e1aca89cebc77a9b92037b7d700c422cdf6c3774d4883f4652f641f3f705')throw Error('Pemeriksaan keamanan model harakat gagal.');
  session=await ort.InferenceSession.create(bytes,{executionProviders:['wasm'],graphOptimizationLevel:'all'});
 })();
 try{await loading;}finally{loading=null;}
}
window.runHarakat=async function(text,pageKey){
 try{
  await init();
  const baseText=strip(text); const chars=Array.from(baseText);
  if(!chars.length){AndroidBridge.onResult(text,pageKey);return;}
  let ids=chars.map(ch=>Number(config.sym2id[ch]??config.sym2id['<unk>']??1));
  let out='';
  for(let start=0;start<ids.length;start+=1024){
   const part=ids.slice(start,start+1024);
   const tensor=new ort.Tensor('int64',BigInt64Array.from(part.map(BigInt)),[1,part.length]);
   const result=await session.run({input_ids:tensor});
   const logits=result.logits.data;
   for(let i=0;i<part.length;i++){
    const ch=chars[start+i];
    if(/[ء-غف-ي]/.test(ch)){
     let best=0,score=-Infinity;
     for(let k=0;k<16;k++){const v=logits[i*16+k];if(v>score){score=v;best=k;}}
     out+=ch+(combos[best]||'');
    }else out+=ch;
   }
  }
  AndroidBridge.onResult(out,pageKey);
 }catch(e){AndroidBridge.onError(String(e&&e.message||e),pageKey);}
};
AndroidBridge.onReady();
</script></body></html>""","text/html","UTF-8",null)
  }
 }
''', "reader state insertion")

# Replace the disabled placeholder with actionable controls and results.
once('''     Text(b.translation,color=Ink,lineHeight=23.sp)
     Spacer(Modifier.height(16.dp));Text("Penjelasan pembelajaran",fontWeight=FontWeight.Bold,color=Forest)''',
'''     Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)){
      OutlinedButton(onClick={
       if(aiBusy)return@OutlinedButton
       aiBusy=true;aiError=""
       val targetPageIndex=pageIndex
       val targetPageText=pages.getOrElse(targetPageIndex){""}
       val targetPageKey=b.id+"_"+targetPageIndex
       harakatWebView.evaluateJavascript("window.runHarakat("+JSONObject.quote(targetPageText)+","+JSONObject.quote(targetPageKey)+")",null)
      },modifier=Modifier.weight(1f),enabled=!aiBusy && harakatReady){Text(if(!harakatReady)"Menyiapkan…" else if(vocalized.isBlank())"Beri Harakat" else "Ulangi Harakat",fontSize=11.sp)}
      OutlinedButton(onClick={
       if(aiBusy)return@OutlinedButton
       aiBusy=true;aiError=""
       val targetPageIndex=pageIndex
       val targetPageText=pages.getOrElse(targetPageIndex){""}
       val targetPageKey=b.id+"_"+targetPageIndex
       scope.launch {
        try {
         val result=withContext(Dispatchers.IO) {
          val translator=Translation.getClient(TranslatorOptions.Builder().setSourceLanguage(TranslateLanguage.ARABIC).setTargetLanguage(TranslateLanguage.INDONESIAN).build())
          try {
           Tasks.await(translator.downloadModelIfNeeded(DownloadConditions.Builder().build()))
           targetPageText.chunked(2800).joinToString("\\n") { part -> Tasks.await(translator.translate(part)) }
          } finally { translator.close() }
         }
         prefs.edit().putString("translation_"+targetPageKey,result).apply()
         if(pageIndex==targetPageIndex) translated=result
        } catch(e:Exception){aiError="Terjemah gagal: "+(e.message?:e.javaClass.simpleName)}
        finally {aiBusy=false}
       }
      },modifier=Modifier.weight(1f),enabled=!aiBusy){Text(if(translated.isBlank())"Terjemahkan" else "Terjemah ulang",fontSize=11.sp)}
     }
     if(!harakatReady)Text("Menyiapkan mesin harakat. Pastikan internet aktif saat pemakaian pertama.",fontSize=11.sp,color=Muted)
     if(aiBusy)Row(verticalAlignment=Alignment.CenterVertically){CircularProgressIndicator(Modifier.size(16.dp),strokeWidth=2.dp);Spacer(Modifier.width(8.dp));Text("Memproses teks…",fontSize=11.sp,color=Muted)}
     if(aiError.isNotBlank())Text(aiError,fontSize=11.sp,color=Color(0xFFB3261E))
     if(vocalized.isNotBlank()){
      Spacer(Modifier.height(10.dp));Text("Teks berharakat (otomatis)",fontWeight=FontWeight.Bold,color=Forest)
      Text(vocalized,fontSize=font.sp,lineHeight=(font*1.9f).sp,color=Ink,textAlign=TextAlign.End,fontFamily=ArabicFontFamily,modifier=Modifier.fillMaxWidth())
      TextButton(onClick={copyText("Teks berharakat",vocalized)}){Text("Salin harakat")}
     }
     if(translated.isNotBlank()){
      Spacer(Modifier.height(10.dp));Text("Terjemah Indonesia (otomatis)",fontWeight=FontWeight.Bold,color=Forest)
      Text(translated,color=Ink,lineHeight=23.sp)
      TextButton(onClick={copyText("Terjemah Indonesia",translated)}){Text("Salin terjemah")}
     }
     Spacer(Modifier.height(16.dp));Text("Penjelasan pembelajaran",fontWeight=FontWeight.Bold,color=Forest)''',
 "reader AI controls")
once('''     Text("Harakat otomatis, terjemah AI, dan i'rab otomatis belum aktif pada versi offline ini.",fontSize=12.sp,color=Ink,lineHeight=18.sp)''',
'''     Text("Harakat menggunakan model Ichkil yang diunduh pertama kali (sekitar 22 MB), lalu diproses di perangkat. Terjemah memakai model Google ML Kit yang diunduh saat pertama digunakan. Keduanya dapat dipakai offline setelah model tersedia. Hasil otomatis bukan naskah tashih dan wajib diperiksa ustaz/ahli sebelum dijadikan rujukan.",fontSize=12.sp,color=Ink,lineHeight=18.sp)''',
 "remove disabled AI note")

# Keep the hidden WebView alive in the composition so its model runtime can be called.
once(''' Column(m.fillMaxSize().padding(horizontal=16.dp)){''',
''' Column(m.fillMaxSize().padding(horizontal=16.dp)){
  AndroidView(factory={harakatWebView},modifier=Modifier.size(1.dp))''',
 "attach WebView")


# Add searchable chapter headings and improve whole-book Arabic search.
once(''' var findText by remember(b.id){mutableStateOf("")}''',
''' var findText by remember(b.id){mutableStateOf("")}
 var chapterQuery by remember(b.id){mutableStateOf("")}
 var showAllChapters by remember(b.id){mutableStateOf(false)}
 val chapterEntries=remember(pages){
  val rx=Regex("^(باب|كتاب|فصل|الباب|الكتاب|الفصل|المقصد|المطلب|تنبيه|مسألة|مقدمة|خاتمة|BAB |KITAB |FASAL |PASAL |MUQADDIMAH)",RegexOption.IGNORE_CASE)
  val seen=linkedSetOf<String>()
  val found=mutableListOf<Pair<String,Int>>()
  pages.forEachIndexed { idx, page ->
   page.split('\\n').map{it.trim().trim('ـ','-','•','*','[',']','(',')',' ')}
    .filter{it.length in 4..110 && rx.containsMatchIn(it)}
    .forEach{ line -> val key=line.lowercase().replace(Regex("""\\s+""")," "); if(seen.add(key))found.add(line to idx) }o idx) }
  }
  found
 }''', "chapter index state")

once(''' val matches=remember(b.excerpt,findText){if(findText.isBlank()) 0 else Regex(Regex.escape(findText),RegexOption.IGNORE_CASE).findAll(b.excerpt).count()}
 val matchingPages=remember(pages,findText){if(findText.isBlank()) emptyList() else pages.indices.filter{i->pages[i].contains(findText,true)}}''',
''' fun searchNorm(value:String)=value.lowercase().replace('أ','ا').replace('إ','ا').replace('آ','ا').replace('ٱ','ا').replace('ى','ي').replace('ة','ه').filterNot{it in '\\u064B'..'\\u065F'||it=='\\u0670'}.replace(Regex("""\\s+""")," ").trim()
 val normalizedQuery=remember(findText){searchNorm(findText)}
 val matchingPages=remember(pages,normalizedQuery){if(normalizedQuery.isBlank()) emptyList() else pages.indices.filter{i->searchNorm(pages[i]).contains(normalizedQuery)}}
 val matches=remember(pages,normalizedQuery){if(normalizedQuery.isBlank()) 0 else pages.sumOf{page->Regex(Regex.escape(normalizedQuery)).findAll(searchNorm(page)).count()}}
 val filteredChapters=remember(chapterEntries,chapterQuery){chapterEntries.filter{chapterQuery.isBlank()||it.first.contains(chapterQuery,true)}}''',
 "whole book normalized search")

once('''  OutlinedTextField(value=findText,onValueChange={findText=it},modifier=Modifier.fillMaxWidth(),singleLine=true,shape=RoundedCornerShape(12.dp),placeholder={Text("Cari lafaz dalam seluruh naskah…")},leadingIcon={Icon(Icons.Default.Search,null)},trailingIcon={if(findText.isNotBlank())IconButton(onClick={findText=""}){Icon(Icons.Default.Close,"Hapus")}else null})
  if(findText.isNotBlank()) Text("$matches kecocokan · ${matchingPages.size} halaman memuat lafaz ini",fontSize=11.sp,color=Muted,modifier=Modifier.padding(start=8.dp,top=4.dp))''',
'''  OutlinedTextField(value=chapterQuery,onValueChange={chapterQuery=it;showAllChapters=true},modifier=Modifier.fillMaxWidth(),singleLine=true,shape=RoundedCornerShape(12.dp),placeholder={Text("Cari bab / fasal dalam kitab…")},leadingIcon={Icon(Icons.Default.List,null)},trailingIcon={IconButton(onClick={showAllChapters=!showAllChapters}){Icon(Icons.Default.ExpandMore,"Daftar bab")}})
  if(showAllChapters){
   Card(Modifier.fillMaxWidth().heightIn(max=210.dp),colors=CardDefaults.cardColors(containerColor=White)){
    if(filteredChapters.isEmpty()) Text(if(chapterEntries.isEmpty())"Judul bab belum terdeteksi otomatis pada naskah ini." else "Bab tidak ditemukan.",fontSize=12.sp,color=Muted,modifier=Modifier.padding(12.dp))
    else Column(Modifier.verticalScroll(rememberScrollState())){
     filteredChapters.take(80).forEach{entry->
      Text(entry.first,fontSize=13.sp,color=Ink,modifier=Modifier.fillMaxWidth().clickable{pageIndex=entry.second;showAllChapters=false;chapterQuery=entry.first}.padding(horizontal=12.dp,vertical=9.dp))
      HorizontalDivider(color=Cream)
     }
    }
   }
  }
  OutlinedTextField(value=findText,onValueChange={findText=it},modifier=Modifier.fillMaxWidth(),singleLine=true,shape=RoundedCornerShape(12.dp),placeholder={Text("Cari lafaz dalam seluruh naskah…")},leadingIcon={Icon(Icons.Default.Search,null)},trailingIcon={if(findText.isNotBlank())IconButton(onClick={findText=""}){Icon(Icons.Default.Close,"Hapus")}else null})
  if(findText.isNotBlank()) Text("$matches kecocokan · ${matchingPages.size} halaman memuat lafaz ini",fontSize=11.sp,color=Muted,modifier=Modifier.padding(start=8.dp,top=4.dp))''',
 "chapter search interface")


once('''OutlinedButton(onClick={copyText("Terjemah ${b.title}",b.translation)},modifier=Modifier.weight(1f)){Icon(Icons.Default.Translate,null);Spacer(Modifier.width(5.dp));Text("Salin terjemah")}''',
'''OutlinedButton(onClick={copyText("Terjemah ${b.title}",translated.ifBlank{b.translation})},modifier=Modifier.weight(1f),enabled=translated.isNotBlank()||b.translation.isNotBlank()){Icon(Icons.Default.Translate,null);Spacer(Modifier.width(5.dp));Text("Salin terjemah")}''',
 "copy current page translation")

# Preserve line and paragraph breaks for Arabic diacritization instead of flattening the page.
s=s.replace("replace(/\s+/g,' ').trim();", "replace(/\r\n?/g,'\n').replace(/[ \t]+/g,' ').replace(/\n{3,}/g,'\n\n').trim();")

# ML Kit uses Google Maven and AndroidX; ensure the dependencies are present.
build=root/"app/build.gradle.kts"
g=build.read_text(encoding="utf-8")
if "com.google.mlkit:translate" not in g:
    g=g.replace('dependencies {','dependencies {\n    implementation("com.google.mlkit:translate:17.0.3")',1)
build.write_text(g,encoding="utf-8")
main.write_text(s,encoding="utf-8")
build=root/"app/build.gradle.kts"
g=build.read_text(encoding="utf-8")
g=re.sub(r"versionCode\s*=\s*\d+", "versionCode = 17", g, count=1)
g=re.sub(r"versionName\s*=\s*\"[^\"]+\"", "versionName = \"1.10.4\"", g, count=1)
build.write_text(g,encoding="utf-8")
print("AI reader patch applied: Ichkil ONNX WebView harakat + ML Kit Arabic-to-Indonesian translation + per-page cache.")
