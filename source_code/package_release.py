"""Package only explicit release files; run after Windows PyInstaller build."""
from pathlib import Path
import sys, shutil, zipfile, hashlib, json
import PyInstaller
ROOT = Path(__file__).resolve().parent
DIST = ROOT / 'dist' / 'Laras_Map_and_Journal'
OUT = ROOT / 'release'
DOCS = ['LICENSE','NOTICE.txt','README.txt','COMPATIBILITY.txt','CHANGELOG.txt','LEVEL_THEMES.txt','settings.json']
SOURCE = DOCS + ['BUILD.txt','requirements-build.txt','Build Windows EXE.bat','Start MiniMap.bat','package_release.py','journal.ico','minimap.py','journal_audio.py','expedition.py','TEST_REPORT.txt','NEXUS_DESCRIPTION.txt'] + sorted(x.name for x in ROOT.glob('test_*.py'))
assert sys.platform == 'win32' and (DIST/'Laras_Map_and_Journal.exe').is_file() and (DIST/'_internal').is_dir()
# Do not ship journals or logs from a previously launched distribution.
for name in ['exploration.json','markers.json','annotations.json','expedition.json','field_journal.json','minimap.log','surveys']:
    if (DIST/name).exists(): raise RuntimeError('Unexpected personal data in build: '+name)
OUT.mkdir(exist_ok=True)
for name in DOCS: shutil.copy2(ROOT/name,DIST/name)
licenses = DIST/'licenses'; licenses.mkdir(exist_ok=True)
base = Path(sys.base_prefix)
# CPython official installer has LICENSE.txt and Tcl/Tk license files.
for label, candidates in {
    'Python': [base/'LICENSE.txt',base/'LICENSE'],
    'Tcl': list((base/'tcl').glob('tcl*/license.terms')) + list(base.rglob('tcllicense.terms')),
    'Tk': list((base/'tcl').glob('tk*/license.terms')) + list(base.rglob('tklicense.terms')),
    'PyInstaller': [Path(PyInstaller.__file__).parent/'COPYING.txt',Path(PyInstaller.__file__).parent/'LICENSE.txt']
}.items():
    found = next((x for x in [ROOT/'runtime-licenses'/(label+'.txt'), *candidates] if x.is_file()),None)
    if found is None and label in ('Tcl','Tk'):
        # Recover the user's previously obtained 8.6.15 notices only when
        # the installed runtime matches. Never silently skip license checks.
        import tkinter, os
        probe=tkinter.Tk(); probe.withdraw()
        try:
            version=probe.tk.call('info','patchlevel') if label=='Tcl' else probe.tk.call('package','provide','Tk')
        finally: probe.destroy()
        if str(version)=='8.6.15':
            backups=[Path.home()/'Documents'/'Laras_Map_Runtime_Licenses',Path(os.environ.get('SystemRoot',r'C:\Windows'))/'system32'/'runtime-licenses']
            backup=next((folder/(label+'.txt') for folder in backups if (folder/(label+'.txt')).is_file()),None)
            if backup is not None:
                found=ROOT/'runtime-licenses'/(label+'.txt'); found.parent.mkdir(exist_ok=True)
                shutil.copy2(backup,found)
                print('Restored matching '+label+' 8.6.15 license from '+str(backup))
    if found is None and label == 'PyInstaller': continue  # bootloader exception does not require a notice
    if found is None: raise RuntimeError('Missing runtime license: '+label+'; place matching license at runtime-licenses/'+label+'.txt')
    shutil.copy2(found,licenses/(label+'.txt'))
(licenses/'README.txt').write_text('Bundled runtime: CPython '+sys.version+'; PyInstaller '+PyInstaller.__version__+'. Tcl/Tk from the CPython installer. Review the Python license for bundled component notices. PyInstaller bootloader exception applies; application remains GPL-3.0.\n',encoding='utf-8')
source_zip = OUT/'Laras_Map_and_Journal_v1.0_Source.zip'
with zipfile.ZipFile(source_zip,'w',zipfile.ZIP_DEFLATED) as z:
    for name in SOURCE: z.write(ROOT/name,'Laras_Map_and_Journal_v1.0_Source/'+name)
    for f in sorted((ROOT/'runtime-licenses').glob('*.txt')): z.write(f,'Laras_Map_and_Journal_v1.0_Source/runtime-licenses/'+f.name)
shutil.copy2(source_zip,DIST/source_zip.name)
playable = OUT/'Laras_Map_and_Journal_v1.0_Windows_x64.zip'
with zipfile.ZipFile(playable,'w',zipfile.ZIP_DEFLATED) as z:
    for f in sorted(DIST.rglob('*')):
        if f.is_file(): z.write(f,'Laras_Map_and_Journal/'+f.relative_to(DIST).as_posix())
for f in (source_zip,playable):
    (OUT/(f.name+'.sha256')).write_text(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.name+'\n',encoding='ascii')
print(playable)
