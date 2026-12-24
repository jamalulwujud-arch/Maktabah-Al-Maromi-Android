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
    @JavascriptInterface fun onResult(value:String) {
     android.os.Handler(android.os.Looper.getMainLooper()).post {
      vocalized=value
      prefs.edit().putString("harakat_"+activePageKey,value).apply()
      aiBusy=false
      aiError=""
     }
    }
    @JavascriptInterface fun onError(value:String) {
     android.os.Handler(android.os.Looper.getMainLooper()).post { aiBusy=false; aiError=value.take(300) }
    }
   },"AndroidBridge")
   loadDataWithBaseURL("https://huggingface.co","""
<!doctype html><html><head><meta charset="utf-8"></head><body><script type="module">
import * as ort from 'https://cdn.jsdelivr.net/npm/onnxruntime-web@1.20.1/dist/ort.min.mjs';
ort.env.wasm.wasmPaths='https://cdn.jsdelivr.net/npm/onnxruntime-web@1.20.1/dist/';
let session=null, config=null, loading=null;
const base='https://huggingface.co/ichkil/ichkil/resolve/v0.3.0/';
const combos=['','','َ','ُ','ِ','ْ','ّ','َّ','ُّ','ِّ','ً','ٌ','ٍ','ًّ','ٌّ','ٍّ'];
function normalize(t){return t.normalize('NFC').replace(/ٱ/g,'ا').replace(/ی/g,'ي').replace(/ک/g,'ك').replace(/ہ/g,'ه').replace(/[\u200B-\u200F\uFEFF]/g,'').replace(/\s+/g,' ').trim();}
function strip(t){return normalize(t).replace(/[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]/g,'').replace(/ـ/g,'');}
async function init(){
 if(session)return;
 if(loading)return loading;
 loading=(async()=>{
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
window.runHarakat=async function(text){
 try{
  await init();
  const baseText=strip(text); const chars=Array.from(baseText);
  if(!chars.length){AndroidBridge.onResult(text);return;}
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
  AndroidBridge.onResult(out);
 }catch(e){AndroidBridge.onError(String(e&&e.message||e));}
};
</script></body></html>""","text/html","UTF-8",null)
  }
 }
''', "reader state insertion")

# Replace the previous paid-API reader controls with free on-device features.
_start=s.find("  var aiPage by remember(b.id,pageIndex)")
_end=s.find("  Column(Modifier.weight(1f).fillMaxWidth().verticalScroll", _start)
if _start < 0 or _end < 0 or _end <= _start:
    raise SystemExit("Patch gagal: blok AI lama pada ReaderScreen tidak ditemukan")
_controls = """  Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)){
   OutlinedButton(onClick={
    if(aiBusy)return@OutlinedButton
    aiBusy=true;aiError=""
    harakatWebView.evaluateJavascript("window.runHarakat("+JSONObject.quote(pages[pageIndex])+")",null)
   },modifier=Modifier.weight(1f),enabled=!aiBusy){Text("Beri Harakat",fontSize=11.sp)}
   OutlinedButton(onClick={
    if(aiBusy)return@OutlinedButton
    aiBusy=true;aiError=""
    scope.launch {
     try {
      val inputText=pages[pageIndex]
      val result=withContext(Dispatchers.IO) {
       val translator=Translation.getClient(TranslatorOptions.Builder().setSourceLanguage(TranslateLanguage.ARABIC).setTargetLanguage(TranslateLanguage.INDONESIAN).build())
       try {
        Tasks.await(translator.downloadModelIfNeeded(DownloadConditions.Builder().build()))
        inputText.chunked(3000).joinToString("\\\\n") { chunk -> Tasks.await(translator.translate(chunk)) }
       } finally { translator.close() }
      }
      translated=result
      prefs.edit().putString("translation_"+pageKey,result).apply()
     } catch(e:Exception){aiError="Terjemah gagal: "+(e.message?:e.javaClass.simpleName)}
     finally {aiBusy=false}
    }
   },modifier=Modifier.weight(1f),enabled=!aiBusy){Text("Terjemahkan",fontSize=11.sp)}
  }
  if(aiBusy)Row(verticalAlignment=Alignment.CenterVertically){CircularProgressIndicator(Modifier.size(16.dp),strokeWidth=2.dp);Spacer(Modifier.width(8.dp));Text("Memproses teks…",fontSize=11.sp,color=Muted)}
  if(aiError.isNotBlank())Text(aiError,fontSize=11.sp,color=Color(0xFFB3261E))
"""
s=s[:_start]+_controls+s[_end:]

# Replace old paid-API result fields with the local harakat/translation cache and book notes.
_old='''     Text("Teks berharakat (hasil AI)",fontWeight=FontWeight.Bold,color=Forest)
     Text(aiPage.optString("harakat").ifBlank{"Belum tersedia. Tekan AI Harakat."},color=Ink,textAlign=TextAlign.End,fontFamily=ArabicFontFamily)
     Spacer(Modifier.height(16.dp));Text("Terjemah Indonesia (hasil AI)",fontWeight=FontWeight.Bold,color=Forest)
     Text(aiPage.optString("translation").ifBlank{"Belum tersedia. Tekan AI Terjemah."},color=Ink,lineHeight=23.sp)
     Spacer(Modifier.height(16.dp));Text("Penjelasan pembelajaran",fontWeight=FontWeight.Bold,color=Forest)
     Text(aiPage.optString("explanation").ifBlank{"Belum tersedia. Tekan AI Syarah untuk penjelasan dan pencarian rujukan kitab lain."},color=Ink,lineHeight=23.sp)
     Spacer(Modifier.height(12.dp));Text("Sumber: "+b.source+" · Hasil AI perlu ditelaah.",fontSize=10.sp,color=Muted)'''
_new='''     Text("Teks berharakat (otomatis)",fontWeight=FontWeight.Bold,color=Forest)
     Text(vocalized.ifBlank{"Belum tersedia. Tekan Beri Harakat."},color=Ink,textAlign=TextAlign.End,fontFamily=ArabicFontFamily)
     Spacer(Modifier.height(16.dp));Text("Terjemah Indonesia (otomatis)",fontWeight=FontWeight.Bold,color=Forest)
     Text(translated.ifBlank{"Belum tersedia. Tekan Terjemahkan."},color=Ink,lineHeight=23.sp)
     Spacer(Modifier.height(16.dp));Text("Penjelasan / syarah",fontWeight=FontWeight.Bold,color=Forest)
     Text(b.explanation.ifBlank{"Belum ada syarah tersimpan untuk kitab ini. Tambahkan penjelasan melalui data kitab atau catatan faidah."},color=Ink,lineHeight=23.sp)
     Spacer(Modifier.height(12.dp));Text("Harakat dan terjemah otomatis harus diperiksa ahli sebelum dijadikan rujukan.",fontSize=10.sp,color=Muted)'''
if _old not in s: raise SystemExit("Patch gagal: tampilan hasil AI lama tidak ditemukan")
s=s.replace(_old,_new,1)

# Keep the hidden WebView alive in the composition so its model runtime can be called.
once(''' Column(m.fillMaxSize().padding(horizontal=16.dp)){''',
''' Column(m.fillMaxSize().padding(horizontal=16.dp)){
  AndroidView(factory={harakatWebView},modifier=Modifier.size(1.dp))''',
 "attach WebView")

# ML Kit uses Google Maven and AndroidX; ensure the dependencies are present.
build=root/"app/build.gradle.kts"
g=build.read_text(encoding="utf-8")
if "com.google.mlkit:translate" not in g:
    g=g.replace('dependencies {','dependencies {\n    implementation("com.google.mlkit:translate:17.0.3")',1)
build.write_text(g,encoding="utf-8")
main.write_text(s,encoding="utf-8")
build=root/"app/build.gradle.kts"
g=build.read_text(encoding="utf-8")
g=re.sub(r"versionCode\s*=\s*\d+", "versionCode = 14", g, count=1)
g=re.sub(r"versionName\s*=\s*\"[^\"]+\"", "versionName = \"1.10.1\"", g, count=1)
build.write_text(g,encoding="utf-8")
print("AI reader patch applied: Ichkil ONNX WebView harakat + ML Kit Arabic-to-Indonesian translation + per-page cache.")
