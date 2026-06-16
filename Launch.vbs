Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "cmd /c "".venv\Scripts\python.exe"" PhantomScript.pyw", 0, False
