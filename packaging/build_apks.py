"""Build local-resource APKs for the two Windows-server clients."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def write_startup_assets(game):
    from tools.resources.scan_eab_cache import parse_eab

    assets, offset, raw = parse_eab(game / "resource/China/eab/preload.eab")
    names = {"new_title.png", "loading.png", "loading_off.png", "loading_on.png", "loading_dorai.png"}
    out = game / "startup"
    out.mkdir(exist_ok=True)
    for asset in assets:
        length = int(asset["s"])
        name = Path(asset["f"]).name
        if name in names:
            (out / name).write_bytes(raw[offset:offset + length])
            names.remove(name)
        offset += length
    if names:
        raise ValueError(f"Missing startup textures: {sorted(names)}")


def release_client(filename):
    code = (ROOT / "client" / "js" / filename).read_text(encoding="utf-8")
    port = 8081 if filename == "main.gallery.js" else 8080
    old = f'"ws://127.0.0.1:{port}"'
    if code.count(old) != 4:
        raise ValueError(f"Unexpected offline endpoint count in {filename}")
    code = code.replace(old, f'(window.FROG_SERVER_URL||{old})')
    for old, new in (
        ('calendar_get_st_reward:[[],!0]', 'calendar_get_st_reward:[["day","month"],!0]'),
        ('var i=Tabikaeru.DataManager.instance().calendarData,n=i.get("beginner"),r=this.getModel(RoleModel).getCreateDay(),o=new Date(1e3*core.Time.getServerTime()),a=i.get("month")[o.getMonth()+1]',
         'var i=Tabikaeru.DataManager.instance().calendarData,n=i.get("beginner"),r=this.getModel(RoleModel).getCreateDay(),o=this.getModel(CalendarModel).offlineChinaDate(),a=i.get("month")[o.getUTCMonth()+1]'),
        ('var s=o.getDate(),c=this.getModel(CalendarModel).getMonthFirstWeek()-1',
         'var s=o.getUTCDate(),c=this.getModel(CalendarModel).getMonthFirstWeek()-1'),
        ('var layout = monthLayout(new Date(core.Time.getServerTime() * 1000));',
         'var date = view.getModel(CalendarModel).offlineChinaDate();\n'
         '        var layout = monthLayout(new Date(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate(), 12));'),
        # Give due solar meals a full tile even when the mask texture is transparent.
        ('u.imageList.push(i);var o=u.imageList.length;',
         'var o=u.imageList.length+1;'
         'if(o<=s&&u.data.st_days[o]){'
         'u.groupDay.removeChildAt(e);i=new eui.Rect(73,65,0);u.groupDay.addChildAt(i,e)}'
         'u.imageList.push(i);'),
        # Render missed beginner gifts in the same grid as every other reward.
        ('o>s&&r++;var a=void 0,h=void 0;o>=s&&n[r]?(a=n[r].item_id,s==o&&u.getModel(CalendarModel).canGetBeginnerReward()&&(h=!0))',
         'var beginnerSlot=r+o-s,beginner=n[beginnerSlot],a=void 0,h=void 0;'
         'beginner&&!u.data.new_flag[beginnerSlot-1]&&!(o<=s&&u.data.st_days[o]&&u.getModel(CalendarModel).canGetStReward())?(a=beginner.item_id,h=o<=s)'),
        ('p=function(){d.visible=f.visible=!1}',
         'p=function(){u.refreshRewardIcon(o,beginnerSlot,beginner,d,f)}'),
        ('return s==o&&t.getModel(CalendarModel).canGetBeginnerReward()?void t.getModel(CalendarModel).req_beginer_reward():',
         'var model=t.getModel(CalendarModel);'
         'return beginner&&!model.data.new_flag[beginnerSlot-1]&&!(t.data.st_days[o]&&model.canGetStReward())?'
         'void(o==s?model.req_beginer_reward(p):model.req_code_reward(beginner.code,function(){p&&p();model.checkRedot()})):'),
        ('t.data.st_days[o]&&t.getModel(CalendarModel).canGetStReward()?void t.getModel(CalendarModel).req_st_reward(o,p)',
         't.data.st_days[o]?void model.req_st_reward(o,p)'),
        ('u.imageList.length<=s&&(i.alpha=0,i.addEventListener(egret.TouchEvent.TOUCH_TAP,function(){',
         'u.imageList.length<=s&&(i.alpha=.001,i.touchEnabled=!0,i.addEventListener(egret.TouchEvent.TOUCH_TAP,function(){'),
        # The original task panel also needs to render when there is no daily note.
        ('var i=new Date(1e3*core.Time.getServerTime()),n=i.getDate();i.setDate(this.day),this.btnShare.visible=n==this.day;var r=(i.getMonth()+1<10?"0":"")+(i.getMonth()+1)+"月"+((i.getDate()<10?"0":"")+i.getDate())+"日";this.lbTime.text=r,this.lbYear.text=i.getFullYear()+"年"',
         'var i=this.getModel(CalendarModel).offlineChinaDate(),n=i.getUTCDate();i.setUTCDate(this.day),this.btnShare.visible=n==this.day;var r=(i.getUTCMonth()+1<10?"0":"")+(i.getUTCMonth()+1)+"月"+((i.getUTCDate()<10?"0":"")+i.getUTCDate())+"日";this.lbTime.text=r,this.lbYear.text=i.getUTCFullYear()+"年"'),
        ('var o=this.data.note_list[this.day-1];if(n==this.day)',
         'var o=this.data.note_list[this.day-1];if(n==this.day&&!this.data.st_days[this.day])'),
        ('l=c.pic+"_png",h={left:egret.HorizontalAlign.LEFT,right:egret.HorizontalAlign.RIGHT,middle:egret.HorizontalAlign.CENTER},u=0;u<c.desc_list.length;',
         'l=c?c.pic+"_png":null,h={left:egret.HorizontalAlign.LEFT,right:egret.HorizontalAlign.RIGHT,middle:egret.HorizontalAlign.CENTER},u=0;c&&u<c.desc_list.length;'),
        ('this.lbAuthor.text=c.author;var g=this.data.st_days[this.day]',
         'this.lbAuthor.text=c?c.author:"";var g=this.data.st_days[this.day]'),
        ('var v=this.data.task_list[u],d=this.groupTask.getChildAt(u);d.text=_(f[u],v.pro)',
         'var v=this.data.task_list.find(function(task){return task&&task.id==u+1})||{pro:0,complete:!1},d=this.groupTask.getChildAt(u);d.text=_(f[u],v.pro)'),
        ('l=Tabikaeru.path.formatPathImage(m.img)}Promise.all([RES.getResAsync(l)])',
         'l=Tabikaeru.path.formatPathImage(m.img)}l&&Promise.all([RES.getResAsync(l)])'),
        ('a&&u.getModel(CalendarModel).canGetStReward()&&(h=!0)', 'a&&o<=s&&u.getModel(CalendarModel).canGetStReward()&&(h=!0)'),
        ('title:_("不倒翁"),onTap:this.onTumblerTap',
         'title:_("不倒翁({0}/{1})",r.length,Tabikaeru.DataManager.instance().TumblerData.count()),onTap:this.onTumblerTap'),
        ('calendar_get_luck_reward:[[],!0]', 'calendar_get_luck_reward:[["day","month"],!0]'),
        ('s==o&&t.getModel(CalendarModel).canGetLuckyReward()?void',
         'o<=s&&t.data.lucky_days[o]&&t.getModel(CalendarModel).canGetLuckyReward()?void'),
        ('s==o&&u.getModel(CalendarModel).canGetLuckyReward()&&(h=!0)',
         'o<=s&&u.getModel(CalendarModel).canGetLuckyReward()&&(h=!0)'),
    ):
        if code.count(old) != 1:
            raise ValueError(f"Unexpected client code in {filename}: {old}")
        code = code.replace(old, new)
    return code.replace('return t.timeout=2e3,t', 'return t.timeout=15e3,t')


def write_bootstrap(game, desktop=False):
    write_startup_assets(game)
    theme = game / "js/default.thm.js"
    skins = theme.read_text(encoding="utf-8")
    start = skins.index("['resource/China/skins/Shop/Shop.exml']")
    end = skins.index("['resource/China/skins/Shop/ShopAdsSkin.exml']", start)
    shop = skins[start:end]
    shop = shop.replace('[-107,"hostComponent.safe_top"],[1],this.shopScroller', '[-82,"hostComponent.safe_top"],[1],this.shopScroller')
    shop = shop.replace('t.height = 582;\n\t\tt.left = 0;\n\t\tt.name = "shopScroller";', 't.height = 592;\n\t\tt.left = 0;\n\t\tt.name = "shopScroller";')
    if '[-82,"hostComponent.safe_top"],[1],this.shopScroller' not in shop or "t.height = 592;" not in shop:
        raise ValueError("Unexpected shop layout in default.thm.js")
    skins = skins[:start] + shop + skins[end:]
    start = skins.index("['resource/China/skins/Furniture/FurnitureShopSkin.exml']")
    end = skins.index("generateEUI.paths[", start + 5)
    stall = skins[start:end]
    stall = stall.replace('["hostComponent.safe_top"],[0],this.shopScroller,"verticalCenter"',
                          '[-64,"hostComponent.safe_top"],[1],this.shopScroller,"verticalCenter"')
    stall = stall.replace('t.height = 842;', 't.height = 640;')
    if '[-64,"hostComponent.safe_top"],[1],this.shopScroller' not in stall or "t.height = 640;" not in stall:
        raise ValueError("Unexpected furniture shop layout in default.thm.js")
    theme.write_text(skins[:start] + stall + skins[end:], encoding="utf-8")
    manifest = json.loads((game / "manifest.json").read_text(encoding="utf-8"))
    scripts = manifest["initial"] + ["js/default.thm.js"]
    if not desktop:
        scripts += ["js/main.min.js", "js/offline-shell.js"]
    tags = "\n".join(f'<script src="{path}"></script>' for path in scripts)
    if desktop:
        tags += '''<script>
var query=new URLSearchParams(location.search);
if(query.get("desktopApp")==="1")document.body.classList.add("desktop-game");
window.FROG_SERVER_URL=query.get("mobile")==="1"?"ws://frog-mobile.local":"ws://127.0.0.1:"+Number(query.get("serverPort"));
function loadMain(){
var main=document.createElement("script");
main.src=query.get("edition")==="gallery"?"js/main.gallery.js":"js/main.normal.js";
main.onload=function(){var shim=document.createElement("script");shim.src="js/offline-shell.js";document.body.appendChild(shim);};
document.body.appendChild(main);
}
if(query.get("mobile")==="1"){
var bridge=document.createElement("script");bridge.src="../socket.js";bridge.onload=loadMain;document.body.appendChild(bridge);
}else loadMain();
</script>'''
    html = '''<!doctype html><html><head><meta charset="utf-8"><title>旅行青蛙·中国之旅</title>
<link rel="icon" type="image/png" href="icon.png">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<style>html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:#fff}
#frog-loading{position:fixed;inset:0;z-index:5;display:grid;place-content:center;justify-items:center;gap:clamp(12px,3vh,28px);background:#fff;pointer-events:none}
#frog-loading img{width:min(76vw,350px);height:auto}#frog-loading .reading{width:min(35vw,150px)}
#frog-loading .frog{width:min(45vw,220px);aspect-ratio:280/118;background:url(startup/loading_dorai.png) center 66.7%/274.3% auto no-repeat}
.desktop-game{overflow-x:auto;overflow-y:hidden;scrollbar-width:thin;scrollbar-color:transparent transparent}.desktop-game:hover{scrollbar-color:#526b4266 transparent}.desktop-game .egret-player{min-width:56.338vh}
#desktop-rotate{display:none}
@media (orientation:landscape){.desktop-game .egret-player,.desktop-game #frog-loading{visibility:hidden}.desktop-game #desktop-rotate{position:fixed;inset:0;z-index:100;display:grid;place-items:center;padding:24px;text-align:center;background:#fff;color:#414b37;font:600 clamp(24px,4vw,34px)/1.5 sans-serif}}
#frog-loading .bar{width:min(58vw,300px);height:clamp(14px,2.5vh,26px);background:url(startup/loading_off.png) center/100% 100%;overflow:hidden}
#frog-loading .bar::before{content:"";display:block;width:100%;height:100%;background:url(startup/loading_on.png) center/100% 100%;animation:read 1.7s ease-out both;transform-origin:left}
@keyframes read{from{transform:scaleX(.16)}to{transform:scaleX(.94)}}
</style>
</head><body><div id="frog-loading" role="status" aria-label="正在读取中"><img src="startup/new_title.png" alt="旅行青蛙·中国之旅"><img class="reading" src="startup/loading.png" alt=""><div class="bar"></div><div class="frog"></div></div><div id="desktop-rotate">请将窗口调整为竖屏比例。</div><div class="egret-player" data-entry-class="Main" data-orientation="portrait"
data-scale-mode="fixedHeight" data-frame-rate="60" data-content-width="640" data-content-height="1136"
data-multi-fingered="1" data-show-fps="false" style="width:100%;height:100%"></div>
<script>window.gameLanguage="China";window.cdn="";window.appVersion="offline";
window.manifestVersion="1088";window.manifestBuild=1;window.resUrl=null;
window.thmUrl="resource/China/default.thm.json";window.frogCode=null;window.frogArgs=null;
if(new URLSearchParams(location.search).get("edition")==="gallery")document.title="旅行青蛙·中国之旅图鉴版";</script>
''' + tags + "</body></html>"
    (game / "index.html").write_text(html, encoding="utf-8")


def cached_json(directory, required):
    for file in directory.iterdir():
        if not file.is_file():
            continue
        try:
            value = json.loads(file.read_text(encoding="utf-8"))
        except (ValueError, UnicodeError):
            continue
        if required in value:
            return value
    raise FileNotFoundError(f"Missing {required} in {directory}")


def assemble_assets(game, base_apk, mirror, cache):
    game.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(base_apk) as z:
        for name in z.namelist():
            if name.startswith("assets/game/") and not name.endswith("/"):
                rel = Path(name.removeprefix("assets/game/"))
                target = game / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(name))
    patch = cached_json(cache / "1088" / "patch.json#", "__version__")
    missing = []
    for rel, entry in patch.items():
        if not isinstance(entry, dict) or "0" not in entry:
            continue
        source = mirror / str(entry["0"]) / rel
        if not source.exists():
            source = cache / str(entry["0"]) / (rel + "#") / str(entry["1"])
        if not source.is_file():
            missing.append(rel)
            continue
        target = game / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    if missing:
        raise FileNotFoundError(f"Hotfix resources missing ({len(missing)}): {missing[:8]}")
    for name in ("config.eab", "reward.eab"):
        source = ROOT / "client" / "config" / name
        if source.exists():
            shutil.copyfile(source, game / "resource" / "China" / "eab" / name)
    shutil.copyfile(ROOT / "client" / "config" / "default.res.json", game / "resource" / "China" / "default.res.json")
    shutil.copyfile(ROOT / "client" / "js" / "default.thm.js", game / "js" / "default.thm.js")
    shutil.copyfile(ROOT / "packaging" / "android" / "offline-shell.js", game / "js" / "offline-shell.js")
    write_bootstrap(game)
    config = game / "resource" / "China" / "gameConfig.json"
    if config.exists():
        value = json.loads(config.read_text(encoding="utf-8"))
        value.update(channelType=1, showLog=False, showGM=False)
        config.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    print(f"Local resources assembled: {len(patch)} patch entries", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--java", type=Path, default=Path(r"C:\Program Files\Java\jre1.8.0_503\bin\java.exe"))
    p.add_argument("--base-apk", type=Path, default=ROOT / "apk" / "base.apk")
    p.add_argument("--mirror", type=Path, default=ROOT / "backup" / "hotfix_mirror_1088")
    p.add_argument("--cache", type=Path, default=ROOT / "hotfix" / "c1_client" / "c1_client" / "release" / "lingxi" / "android")
    p.add_argument("--out", type=Path, default=ROOT / "release" / "TravelFrog" / "apks")
    p.add_argument("--reuse-assets", action="store_true")
    p.add_argument("--edition", choices=["normal", "gallery", "both"], default="both")
    args = p.parse_args()
    work = ROOT / ".build" / "android"
    game = work / "assets" / "game"
    if not args.reuse_assets:
        assemble_assets(game, args.base_apk, args.mirror, args.cache)
    else:
        shutil.copyfile(ROOT / "packaging" / "android" / "offline-shell.js", game / "js" / "offline-shell.js")
        write_bootstrap(game)
    smali = work / "smali" / "org" / "travelfrog" / "offline"
    smali.mkdir(parents=True, exist_ok=True)
    for name in ("MainActivity.smali", "ConsoleClient.smali"):
        shutil.copyfile(ROOT / "packaging" / "android" / name, smali / name)
    drawable = work / "res" / "drawable"
    drawable.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.base_apk) as z:
        icon = next(name for name in z.namelist() if name.startswith("res/drawable") and name.endswith("/icon2.png"))
        (drawable / "icon.png").write_bytes(z.read(icon))
        (game / "icon.png").write_bytes(z.read(icon))
    (work / "apktool.yml").write_text('''version: 2.12.1
apkFileName: Frog.apk
usesFramework:
  ids:
  - 1
sdkInfo:
  minSdkVersion: 24
  targetSdkVersion: 28
packageInfo:
  forcedPackageId: 127
versionInfo:
  versionCode: 1
  versionName: 1.0.0
doNotCompress:
- arsc
- png
- jpg
- mp3
- eab
''', encoding="utf-8")
    args.out.mkdir(parents=True, exist_ok=True)
    for edition, label, source, filename in (
        ("normal", "旅行青蛙·中国之旅离线版", "main.offline.stage6i2.js", "FrogNormal"),
        ("gallery", "旅行青蛙·中国之旅图鉴版", "main.gallery.js", "FrogGallery"),
    ):
        if args.edition != "both" and edition != args.edition:
            continue
        (work / "AndroidManifest.xml").write_text(f'''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="org.travelfrog.offline.{edition}">
<uses-permission android:name="android.permission.INTERNET"/>
<application android:label="{label}" android:icon="@drawable/icon" android:allowBackup="false"
android:usesCleartextTraffic="true" android:theme="@android:style/Theme.Material.Light.NoActionBar.Fullscreen"
android:hardwareAccelerated="true">
<activity android:name="org.travelfrog.offline.MainActivity" android:exported="true" android:screenOrientation="portrait"
android:launchMode="singleTask" android:configChanges="keyboardHidden|orientation|screenSize" android:windowSoftInputMode="adjustResize">
<intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter>
</activity></application></manifest>''', encoding="utf-8")
        (game / "js" / "main.min.js").write_text(release_client(source), encoding="utf-8")
        unsigned = work / (filename + "-unsigned.apk")
        subprocess.run([str(args.java), "-jar", str(ROOT / "tmp" / "apktool_2.12.1.jar"), "b", str(work), "-o", str(unsigned)], check=True)
        subprocess.run([str(args.java), "-jar", str(ROOT / "tmp" / "uber-apk-signer-1.3.0.jar"),
                        "--apks", str(unsigned), "--overwrite"], check=True)
        target = args.out / (filename + ".apk")
        shutil.copyfile(unsigned, target)
        print(f"Built {target} ({target.stat().st_size / 1048576:.1f} MiB)", flush=True)


if __name__ == "__main__":
    main()
