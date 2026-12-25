from pathlib import Path

root=Path("maromi-android/app/src/main")
main=root/"java/id/maromi/maktabah/MainActivity.kt"
s=main.read_text(encoding="utf-8")
s=s.replace("MAKTABAH ASYROFUL MAROMI","MAKTABAH AL-MAROMI")
s=s.replace("Maktabah Asyroful Maromi","Maktabah Al-Maromi")
s=s.replace("مكتبة اشرف المرام","مَكْتَبَةُ الْمَرَامِي")
main.write_text(s,encoding="utf-8")

manifest=root/"AndroidManifest.xml"
m=manifest.read_text(encoding="utf-8")
m=m.replace('android:label="MAKTABAH ASYROFUL MAROMI"','android:label="MAKTABAH AL-MAROMI"')
m=m.replace('android:allowBackup="true"','android:allowBackup="false"')
if 'android:icon="@mipmap/ic_launcher"' not in m:
    m=m.replace('android:allowBackup="false"','android:allowBackup="false"\n        android:icon="@mipmap/ic_launcher"\n        android:roundIcon="@mipmap/ic_launcher_round"')
manifest.write_text(m,encoding="utf-8")

# Scalable emerald-and-gold launcher emblem; vector assets remain crisp at every density.
vector='''<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">
 <path android:fillColor="#004026" android:pathData="M0,0h108v108h-108z"/>
 <path android:fillColor="#0A5738" android:pathData="M0,0h108v108h-108z" android:fillAlpha="0.35"/>
 <path android:fillColor="#D9A52E" android:pathData="M13,91 L13,43 Q13,32 25,28 L54,8 L83,28 Q95,32 95,43 L95,91 L89,91 L89,43 Q89,37 81,34 L54,16 L27,34 Q19,37 19,43 L19,91z"/>
 <path android:fillColor="#F3D477" android:pathData="M54,27 L59,34 L68,34 L68,43 L75,49 L68,55 L68,64 L59,64 L54,71 L49,64 L40,64 L40,55 L33,49 L40,43 L40,34 L49,34z"/>
 <path android:fillColor="#004026" android:pathData="M54,36 L57,42 L64,42 L64,49 L69,53 L64,57 L64,64 L57,64 L54,70 L51,64 L44,64 L44,57 L39,53 L44,49 L44,42 L51,42z"/>
 <path android:fillColor="#F3D477" android:pathData="M54,44 L57,50 L63,53 L57,56 L54,62 L51,56 L45,53 L51,50z"/>
 <path android:fillColor="#F6E6B5" android:pathData="M20,66 Q37,55 54,68 Q71,55 88,66 L88,78 Q70,69 54,82 Q38,69 20,78z"/>
 <path android:fillColor="#D9A52E" android:pathData="M20,66 Q37,55 54,68 L54,82 Q38,69 20,78z M54,68 Q71,55 88,66 L88,78 Q70,69 54,82z"/>
 <path android:fillColor="#FFF0C4" android:pathData="M23,68 Q39,61 51,71 L51,76 Q38,68 23,73z M57,71 Q69,61 85,68 L85,73 Q70,68 57,76z"/>
 <path android:fillColor="#D9A52E" android:pathData="M17,84 Q36,75 54,87 Q72,75 91,84 L91,87 Q72,80 54,93 Q36,80 17,87z"/>
</vector>'''
d=root/"res/mipmap-anydpi"; d.mkdir(parents=True,exist_ok=True)
(d/"ic_launcher.xml").write_text(vector,encoding="utf-8")
(d/"ic_launcher_round.xml").write_text(vector,encoding="utf-8")
fg=root/"res/drawable"; fg.mkdir(parents=True,exist_ok=True)
(fg/"ic_launcher_foreground.xml").write_text(vector,encoding="utf-8")
adaptive='''<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android"><background android:drawable="@color/launcher_background"/><foreground android:drawable="@drawable/ic_launcher_foreground"/></adaptive-icon>'''
d26=root/"res/mipmap-anydpi-v26"; d26.mkdir(parents=True,exist_ok=True)
(d26/"ic_launcher.xml").write_text(adaptive,encoding="utf-8")
(d26/"ic_launcher_round.xml").write_text(adaptive,encoding="utf-8")
colors=root/"res/values"; colors.mkdir(parents=True,exist_ok=True)
(colors/"launcher_colors.xml").write_text('<resources><color name="launcher_background">#004026</color></resources>',encoding="utf-8")
print("MAKTABAH AL-MAROMI branding and emerald-gold launcher icon generated.")
