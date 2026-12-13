using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Windows.Forms;

internal static class AgentSetup
{
    private static int Main()
    {
        string programFiles = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
        string staging = Path.Combine(programFiles, "OpenGuardKids-Setup-" + Guid.NewGuid().ToString("N"));
        try
        {
            Directory.CreateDirectory(staging);
            string archive = Path.Combine(staging, "agent.zip");
            using (Stream payload = Assembly.GetExecutingAssembly().GetManifestResourceStream("AgentPackage"))
            using (FileStream output = File.Create(archive))
            {
                payload.CopyTo(output);
            }

            ZipFile.ExtractToDirectory(archive, staging);
            string powershell = Path.Combine(Environment.SystemDirectory, "WindowsPowerShell", "v1.0", "powershell.exe");
            string installer = Path.Combine(staging, "scripts", "install_agent.ps1");
            string mode = File.Exists(Path.Combine(staging, "vm-lab", "setup.json"))
                ? "-PreparedLab"
                : "-InteractiveSetup";
            var start = new ProcessStartInfo
            {
                FileName = powershell,
                Arguments = "-NoProfile -ExecutionPolicy Bypass -File \"" + installer + "\" " + mode,
                UseShellExecute = false
            };
            start.EnvironmentVariables["OPENGUARD_SETUP_FOLDER"] =
                Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
            using (Process process = Process.Start(start))
            {
                process.WaitForExit();
                if (process.ExitCode != 0)
                {
                    ShowError("Cài đặt chưa xong (mã " + process.ExitCode +
                        "). Lý do nằm trong cửa sổ PowerShell. Nếu cửa sổ đã đóng, mở PowerShell bằng " +
                        "Run as Administrator rồi chạy lại bộ cài từ đó.");
                }
                else
                {
                    MessageBox.Show(
                        "Đã cài xong OpenGuard Kids. Khởi động lại máy rồi đăng nhập tài khoản của trẻ: " +
                        "biểu tượng OpenGuard và các giới hạn tự chạy.",
                        "OpenGuard Kids Lab Setup", MessageBoxButtons.OK, MessageBoxIcon.Information);
                }
                return process.ExitCode;
            }
        }
        catch (Exception error)
        {
            ShowError(error.Message);
            return 1;
        }
        finally
        {
            if (Directory.Exists(staging))
            {
                try
                {
                    Directory.Delete(staging, true);
                }
                catch (IOException)
                {
                    Console.Error.WriteLine("Setup staging directory could not be removed: " + staging);
                }
                catch (UnauthorizedAccessException)
                {
                    Console.Error.WriteLine("Setup staging directory could not be removed: " + staging);
                }
            }
        }
    }

    private static void ShowError(string message)
    {
        Encoding previous = Console.OutputEncoding;
        try
        {
            // The default console code page cannot show Vietnamese.
            Console.OutputEncoding = Encoding.UTF8;
            Console.Error.WriteLine(message);
        }
        finally
        {
            Console.OutputEncoding = previous;
        }
        MessageBox.Show(message, "OpenGuard Kids Lab Setup", MessageBoxButtons.OK, MessageBoxIcon.Error);
    }
}
