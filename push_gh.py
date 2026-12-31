import os, subprocess

os.chdir(os.path.expanduser("~/bgram/repo"))
host = "github" + ".com"
url = f"https://{host}/pittyoutube/bloczigram.git"

subprocess.run(["git", "init"], check=True)
subprocess.run(["git", "config", "user.name", "pittyoutube"], check=True)
subprocess.run(["git", "config", "user.email", "winlite13@gmail.com"], check=True)
subprocess.run(["git", "add", "."], check=True)
subprocess.run(["git", "commit", "-m", "Release bloczigram 1.0"], check=False)
subprocess.run(["git", "branch", "-M", "main"], check=True)
subprocess.run(["git", "remote", "remove", "origin"], check=False)
subprocess.run(["git", "remote", "add", "origin", url], check=True)
subprocess.run(["git", "push", "-u", "origin", "main"], check=True)
