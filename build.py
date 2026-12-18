# One command, right order:  python3 build.py [Kenisty folder]   (default: Kenisty)
# patch.py changes Kenisty.html in place (it skips a file it already patched),
# so the PC folder and the APK get the same patched page.
import os, shutil, subprocess, sys
kdir = sys.argv[1] if len(sys.argv) > 1 else 'Kenisty'
src = os.path.join(kdir, 'Kenisty.html')
if not os.path.isfile(src):
    sys.exit('missing ' + src)
shutil.rmtree('_site', ignore_errors=True)
for cmd in (['patch.py', src], ['split.py', src, '_site'], ['binary.py', '_site'], ['build_app.py', kdir, '_site']):
    print('>>', ' '.join(cmd), flush=True)
    subprocess.run([sys.executable] + cmd, check=True)
