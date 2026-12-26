// Windows launcher for the portable FILCAST runtime.
package main

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
	"unsafe"
)

func alert(message string) {
	text, _ := syscall.UTF16PtrFromString(message)
	title, _ := syscall.UTF16PtrFromString("FILCAST Desktop 4")
	syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(
		0, uintptr(unsafe.Pointer(text)), uintptr(unsafe.Pointer(title)), 0x10,
	)
}

func logTail(path string) string {
	data, err := os.ReadFile(path)
	if err != nil || len(data) == 0 {
		return "Log tidak berisi rincian tambahan."
	}
	if len(data) > 4000 {
		data = data[len(data)-4000:]
	}
	return string(data)
}

func main() {
	executable, err := os.Executable()
	if err != nil {
		alert(err.Error())
		return
	}
	root := filepath.Dir(executable)
	pythonPath := filepath.Join(root, "runtime", "python.exe")
	appPath := filepath.Join(root, "app", "desktop.py")
	for _, required := range []string{pythonPath, appPath} {
		if _, statErr := os.Stat(required); statErr != nil {
			alert("File wajib tidak ditemukan:\n" + required + "\n\nEkstrak seluruh paket FILCAST ke satu folder.")
			return
		}
	}
	dataDir := filepath.Join(root, "data")
	if err = os.MkdirAll(dataDir, 0755); err != nil {
		alert("Folder data tidak dapat dibuat. Pilih folder aplikasi yang dapat ditulis.\n" + err.Error())
		return
	}
	logPath := filepath.Join(dataDir, "desktop.log")
	logFile, err := os.OpenFile(logPath, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0644)
	if err != nil {
		alert(err.Error())
		return
	}
	defer logFile.Close()
	command := exec.Command(pythonPath, "-u", appPath)
	command.Dir = root
	command.Env = append(os.Environ(), "PYTHONUTF8=1", "PYTHONUNBUFFERED=1", "FILCAST_DATA_DIR="+dataDir)
	command.SysProcAttr = &syscall.SysProcAttr{CreationFlags: 0x08000000}
	command.Stdout = logFile
	command.Stderr = logFile
	if err = command.Run(); err != nil {
		logFile.Sync()
		alert(fmt.Sprintf("Aplikasi berhenti dengan error: %v\n\nRincian terakhir:\n%s\n\nLog lengkap:\n%s", err, logTail(logPath), logPath))
	}
}

