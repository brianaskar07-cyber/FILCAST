using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;

internal static class Launcher
{
    private static void ShowError(string message)
    {
        MessageBox.Show(message, "FILCAST Desktop 4", MessageBoxButtons.OK, MessageBoxIcon.Error);
    }

    private static string LogTail(string path)
    {
        if (!File.Exists(path)) return "Log tidak tersedia.";
        string text = File.ReadAllText(path);
        if (text.Length > 4000) text = text.Substring(text.Length - 4000);
        return String.IsNullOrWhiteSpace(text) ? "Log tidak berisi rincian tambahan." : text;
    }

    [STAThread]
    private static int Main()
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, "runtime", "python.exe");
        string app = Path.Combine(root, "app", "desktop.py");
        foreach (string required in new[] { python, app })
        {
            if (!File.Exists(required))
            {
                ShowError("File wajib tidak ditemukan:\n" + required + "\n\nEkstrak seluruh paket FILCAST ke satu folder.");
                return 2;
            }
        }

        string dataDir = Path.Combine(root, "data");
        string logPath = Path.Combine(dataDir, "desktop.log");
        try
        {
            Directory.CreateDirectory(dataDir);
            using (var log = new StreamWriter(logPath, false, new UTF8Encoding(false)))
            using (var process = new Process())
            {
                process.StartInfo = new ProcessStartInfo
                {
                    FileName = python,
                    Arguments = "-u \"" + app + "\"",
                    WorkingDirectory = root,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    WindowStyle = ProcessWindowStyle.Normal,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true
                };
                process.StartInfo.EnvironmentVariables["PYTHONUTF8"] = "1";
                process.StartInfo.EnvironmentVariables["PYTHONUNBUFFERED"] = "1";
                process.StartInfo.EnvironmentVariables["FILCAST_DATA_DIR"] = dataDir;
                process.OutputDataReceived += delegate(object sender, DataReceivedEventArgs args)
                {
                    if (args.Data != null) lock (log) { log.WriteLine(args.Data); log.Flush(); }
                };
                process.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs args)
                {
                    if (args.Data != null) lock (log) { log.WriteLine(args.Data); log.Flush(); }
                };
                if (!process.Start()) throw new InvalidOperationException("Runtime Python tidak dapat dimulai.");
                process.BeginOutputReadLine();
                process.BeginErrorReadLine();
                process.WaitForExit();
                if (process.ExitCode != 0)
                {
                    ShowError("Aplikasi berhenti dengan kode " + process.ExitCode + ".\n\nRincian terakhir:\n" + LogTail(logPath) + "\n\nLog lengkap:\n" + logPath);
                }
                return process.ExitCode;
            }
        }
        catch (Exception error)
        {
            ShowError("Aplikasi gagal dijalankan: " + error.Message + "\n\nLog:\n" + logPath);
            return 1;
        }
    }
}

