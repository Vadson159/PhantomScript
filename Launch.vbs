Set fso = CreateObject("Scripting.FileSystemObject")
Set WshShell = CreateObject("WScript.Shell")
rootDir = fso.GetParentFolderName(WScript.ScriptFullName)
WshShell.CurrentDirectory = rootDir
pyw = rootDir & "\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(pyw) Then
    pyw = rootDir & "\.venv\Scripts\python.exe"
End If
WshShell.Run """" & pyw & """ """ & rootDir & "\PhantomScript.pyw""", 0, False
