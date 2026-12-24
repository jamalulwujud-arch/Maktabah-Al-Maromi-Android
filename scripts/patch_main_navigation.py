from pathlib import Path
p=Path("maromi-android/app/src/main/java/id/maromi/maktabah/MainActivity.kt")
s=p.read_text(encoding="utf-8")
# Add horizontal scrolling for six mobile navigation destinations.
if "import androidx.compose.foundation.horizontalScroll" not in s:
    s=s.replace("import androidx.compose.foundation.clickable", "import androidx.compose.foundation.clickable\\nimport androidx.compose.foundation.horizontalScroll\\nimport androidx.compose.ui.draw.clip")
old=''' val books=remember(custom,faedahBooks){val x=mutableListOf<Book>();for(i in 0 until custom.length()){val o=custom.optJSONObject(i)?:continue;x+=Book(o.optString("id"),o.optString("title"),o.optString("arabicTitle"),o.optString("author"),o.optString("category","Lainnya"),o.optString("description"),o.optString("excerpt"),o.optString("translation"),o.optString("explanation"),"Kitab tambahan",o.optString("dbPath"))};faedahBooks+x}'''
new=''' val books=remember(custom){val x=mutableListOf<Book>();for(i in 0 until custom.length()){val o=custom.optJSONObject(i)?:continue;x+=Book(o.optString("id"),o.optString("title"),o.optString("arabicTitle"),o.optString("author"),o.optString("category","Lainnya"),o.optString("description"),o.optString("excerpt"),o.optString("translation"),o.optString("explanation"),"Kitab tambahan",o.optString("dbPath"))};x}'''
if old not in s: raise SystemExit("Books source pattern mismatch")
s=s.replace(old,new)
oldnav='''bottomBar={if(selected==null)NavigationBar(containerColor=White){listOf("Beranda","Kitab","Cari","Catatan","Lainnya").forEach{val ic=when(it){"Beranda"->Icons.Default.Home;"Kitab"->Icons.Default.MenuBook;"Cari"->Icons.Default.Search;"Catatan"->Icons.Default.Bookmark;else->Icons.Default.Apps};NavigationBarItem(selected=page==it,onClick={page=it},icon={Icon(ic,null)},label={Text(it,fontSize=10.sp)})}}},'''
newnav='''bottomBar={if(selected==null)Surface(color=White,shadowElevation=8.dp){Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal=8.dp,vertical=7.dp),horizontalArrangement=Arrangement.spacedBy(5.dp)){listOf("Beranda","Faidah","Kitab","Bahtsul Masail","Asisten Santri","Pengaturan").forEach{val ic=when(it){"Beranda"->Icons.Default.Home;"Faidah"->Icons.Default.Lightbulb;"Kitab"->Icons.Default.MenuBook;"Bahtsul Masail"->Icons.Default.Forum;"Asisten Santri"->Icons.Default.AutoAwesome;else->Icons.Default.Settings};val short=when(it){"Bahtsul Masail"->"Masail";"Asisten Santri"->"Asisten";"Pengaturan"->"Setelan";else->it};Column(Modifier.width(72.dp).clip(RoundedCornerShape(13.dp)).background(if(page==it)Forest.copy(alpha=.09f) else Color.Transparent).clickable{page=it}.padding(vertical=6.dp),horizontalAlignment=Alignment.CenterHorizontally){Icon(ic,null,tint=if(page==it)Forest else Muted,modifier=Modifier.size(21.dp));Spacer(Modifier.height(3.dp));Text(short,fontSize=10.sp,maxLines=1,softWrap=false,color=if(page==it)Forest else Muted,fontWeight=if(page==it)FontWeight.Bold else FontWeight.Normal)}}}}},'''
if oldnav not in s: raise SystemExit("Navigation source pattern mismatch")
s=s.replace(oldnav,newnav)
start=s.index('     "Kitab"->LibraryScreen(')
end=s.index('     "Bahtsul Masail"->MasailScreen(',start)
s=s[:start]+'''     "Faidah"->FaidahScreen(faedahBooks,notes,{addNote=true},{idx->notes=removeAt(notes,idx);saveArray(ctx,"notes",notes)},Modifier.padding(p))
     "Kitab"->LibraryScreen(books,filtered,category,{category=it},{book,pageIndex->selectedPage=pageIndex;selected=book},{importLauncher.launch(arrayOf("*/*"))},{showBookForm=true;editingBook=null},{b->if(b.dbPath.isBlank()){editingBook=b;showBookForm=true}},{b->custom=removeBook(custom,b.id);saveArray(ctx,"books",custom);message="Kitab dihapus."},Modifier.padding(p))
'''+s[end:]
# Keep Bahtsul Masail and Asisten Santri as separate destinations; Settings is the existing MoreScreen.
s=s.replace('''     "Profil"->ProfileScreen(Modifier.padding(p))
     else->MoreScreen''','''     else->MoreScreen''')
marker='''@Composable fun LibraryScreen(all:List<Book>,filtered:List<Book>,category:String,onCat:(String)->Unit,open:(Book)->Unit,onImport:()->Unit,onAdd:()->Unit,onEdit:(Book)->Unit,onDelete:(Book)->Unit,m:Modifier=Modifier){'''
faidah='''@Composable fun FaidahScreen(items:List<Book>,notes:JSONArray,onAdd:()->Unit,onDelete:(Int)->Unit,m:Modifier=Modifier){
 var query by remember { mutableStateOf("") }
 val found=remember(items,query){items.filter{query.isBlank()||listOf(it.title,it.author,it.category,it.description,it.excerpt,it.translation,it.explanation,it.source).any{v->v.contains(query,true)}}}
 Column(m.fillMaxSize().padding(18.dp)){
  Row(verticalAlignment=Alignment.CenterVertically){Column(Modifier.weight(1f)){Text("Faidah",fontSize=25.sp,fontWeight=FontWeight.Bold,color=Forest);Text(found.size.toString()+" faidah ditemukan",fontSize=12.sp,color=Muted)};Button(onClick=onAdd){Icon(Icons.Default.Add,null);Text("Catat")}}
  OutlinedTextField(query,{query=it},Modifier.fillMaxWidth(),singleLine=true,placeholder={Text("Cari faidah dan ibarah…")},leadingIcon={Icon(Icons.Default.Search,null)})
  LazyColumn(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(8.dp),contentPadding=PaddingValues(vertical=10.dp)){
   items(found){b->Card(colors=CardDefaults.cardColors(containerColor=White)){Column(Modifier.padding(12.dp)){Text(b.title,fontWeight=FontWeight.Bold,color=Forest);if(b.author.isNotBlank())Text(b.author,fontSize=11.sp,color=Muted);Text(b.excerpt,fontSize=15.sp,color=Ink,textAlign=TextAlign.End,fontFamily=ArabicFontFamily);Text(b.translation,fontSize=13.sp,color=Ink);Text(b.explanation,fontSize=12.sp,color=Muted);Text(b.source,fontSize=10.sp,color=Gold)}}}
   item{Text("Catatan faidah pribadi",fontWeight=FontWeight.Bold,color=Forest)}
   items(notes.length()){i->val o=notes.optJSONObject(i)?:JSONObject();Card(colors=CardDefaults.cardColors(containerColor=White)){Row(Modifier.fillMaxWidth().padding(12.dp),verticalAlignment=Alignment.CenterVertically){Column(Modifier.weight(1f)){Text(o.optString("title"),fontWeight=FontWeight.Bold,color=Forest);Text(o.optString("body"),fontSize=13.sp,color=Ink)};IconButton(onClick={onDelete(i)}){Icon(Icons.Default.Delete,null)}}}}
  }
 }
}
'''
if marker not in s: raise SystemExit("Library function marker missing")
s=s.replace(marker,faidah+marker)
# Library menu gets its own query and body-page result list.
s=s.replace('''@Composable fun LibraryScreen(all:List<Book>,filtered:List<Book>,category:String,onCat:(String)->Unit,open:(Book)->Unit,onImport:()->Unit,onAdd:()->Unit,onEdit:(Book)->Unit,onDelete:(Book)->Unit,m:Modifier=Modifier){''',
'''@Composable fun LibraryScreen(all:List<Book>,filtered:List<Book>,category:String,onCat:(String)->Unit,open:(Book,Int)->Unit,onImport:()->Unit,onAdd:()->Unit,onEdit:(Book)->Unit,onDelete:(Book)->Unit,m:Modifier=Modifier){
 var search by remember { mutableStateOf("") }
 var hits by remember { mutableStateOf<List<BookPageHit>>(emptyList()) }
 var searching by remember { mutableStateOf(false) }
 LaunchedEffect(search,all,category){if(search.isBlank()){hits=emptyList();searching=false}else{searching=true;val term=search;val result=withContext(Dispatchers.IO){searchBookPages(all.filter{category=="Semua"||it.category==category},term)};if(term==search)hits=result;searching=false}}''')
s=s.replace('''  Text("Tambah kitab sendiri atau impor koleksi berformat JSON.",fontSize=11.sp,color=Muted)
  Spacer(Modifier.height(10.dp))''','''  Text("Impor kitab SQLite/DB/JSON dan cari sampai ke isi halaman.",fontSize=11.sp,color=Muted)
  OutlinedTextField(search,{search=it},Modifier.fillMaxWidth(),singleLine=true,placeholder={Text("Cari isi kitab: ijma / إجماع…")},leadingIcon={Icon(Icons.Default.Search,null)})
  Spacer(Modifier.height(8.dp))''')
s=s.replace('''  if(filtered.isEmpty())EmptyState("Kitab tidak ditemukan","Ubah kata kunci atau kategori.")
  else LazyColumn(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(10.dp),contentPadding=PaddingValues(bottom=18.dp)){
   items(filtered){b->BookManageCard(b,{open(b)},{onEdit(b)},{onDelete(b)})}
  }''','''  if(search.isNotBlank()){
   if(searching)Text("Mencari seluruh halaman kitab…",fontSize=12.sp,color=Muted) else Text(hits.size.toString()+" halaman ditemukan",fontSize=12.sp,color=Muted)
   LazyColumn(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(8.dp)){items(hits){h->Card(Modifier.fillMaxWidth().clickable{open(h.book,h.pageIndex)},colors=CardDefaults.cardColors(containerColor=White)){Column(Modifier.padding(12.dp)){Text(h.book.title,fontWeight=FontWeight.Bold,color=Forest);Text(h.pageLabel,fontSize=11.sp,color=Gold);Text(h.snippet,fontSize=13.sp,color=Ink,maxLines=4)}}}}
  }else if(filtered.isEmpty())EmptyState("Belum ada kitab","Impor kitab melalui tombol Impor.")
  else LazyColumn(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(10.dp),contentPadding=PaddingValues(bottom=18.dp)){items(filtered){b->BookManageCard(b,{open(b,0)},{onEdit(b)},{onDelete(b)})}}''')
p.write_text(s,encoding="utf-8")
