using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.7.2")]

internal sealed class StandaloneLauncher : Form
{
    private const string FooterMagic = "WCPKG001";
    private const int FooterSize = 48;
    private static readonly string[] RequiredFiles = {
        @"game\project.godot", @"game\engine\Godot.exe", @"game\bin\world_conquest.dll",
        @"game\.godot\extension_list.cfg", @"game\.godot\wc_packaged_assets"
    };

    private readonly string executable;
    private readonly string destination;
    private readonly long payloadOffset;
    private readonly long payloadLength;
    private readonly CancellationTokenSource cancellation = new CancellationTokenSource();
    private readonly ProgressBar progress = new ProgressBar();
    private bool finished;

    private StandaloneLauncher(string executable, string destination, long offset, long length)
    {
        this.executable = executable;
        this.destination = destination;
        payloadOffset = offset;
        payloadLength = length;
        Text = "World Conquest";
        ClientSize = new Size(420, 100);
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MinimizeBox = false;
        MaximizeBox = false;
        Controls.Add(new Label {
            Text = "A játék előkészítése az első indításhoz…",
            Location = new Point(20, 18), AutoSize = true
        });
        progress.SetBounds(20, 50, 380, 22);
        Controls.Add(progress);
        Shown += Prepare;
    }

    [STAThread]
    private static int Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        try
        {
            string executable = Application.ExecutablePath;
            using (var stream = File.OpenRead(executable))
            using (var reader = new BinaryReader(stream))
            {
                if (stream.Length < FooterSize)
                    throw new InvalidDataException("A játékfájl hiányos.");
                stream.Position = stream.Length - FooterSize;
                string magic = new string(reader.ReadChars(FooterMagic.Length));
                long length = reader.ReadInt64();
                long offset = stream.Length - FooterSize - length;
                string version = BitConverter.ToString(reader.ReadBytes(32)).Replace("-", "");
                if (magic != FooterMagic || length <= 0 || offset <= 0)
                    throw new InvalidDataException("A játékfájl hiányos vagy sérült.");

                string local = Environment.GetEnvironmentVariable("LOCALAPPDATA");
                if (String.IsNullOrEmpty(local))
                    local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
                string destination = Path.GetFullPath(Path.Combine(local, "WorldConquest", "Portable", version.Substring(0, 20)));
                if (IsReady(destination))
                {
                    StartGame(destination);
                    return 0;
                }
                using (var window = new StandaloneLauncher(executable, destination, offset, length))
                {
                    Application.Run(window);
                    return window.exitCode;
                }
            }
        }
        catch (Exception error)
        {
            ShowError(error);
            return 1;
        }
    }

    private int exitCode;

    private async void Prepare(object sender, EventArgs args)
    {
        try
        {
            var updates = new Progress<int>(value => { if (!IsDisposed) progress.Value = value; });
            await Task.Run(() => Unpack(updates, cancellation.Token));
            cancellation.Token.ThrowIfCancellationRequested();
            StartGame(destination);
        }
        catch (OperationCanceledException)
        {
            exitCode = 2;
        }
        catch (Exception error)
        {
            exitCode = 1;
            ShowError(error);
        }
        finally
        {
            finished = true;
            Close();
        }
    }

    protected override void OnFormClosing(FormClosingEventArgs args)
    {
        if (!finished && args.CloseReason == CloseReason.UserClosing)
        {
            cancellation.Cancel();
            Hide();
            args.Cancel = true;
        }
        base.OnFormClosing(args);
    }

    private static void ShowError(Exception error)
    {
        Console.Error.WriteLine(error);
        MessageBox.Show("A World Conquest indítása sikertelen.\r\n\r\n" + error.Message,
            "World Conquest", MessageBoxButtons.OK, MessageBoxIcon.Error);
    }

    private static bool IsReady(string directory)
    {
        if (!File.Exists(WindowsPath(Path.Combine(directory, "ready")))) return false;
        foreach (string file in RequiredFiles)
            if (!File.Exists(WindowsPath(Path.Combine(directory, file)))) return false;
        return true;
    }

    private static string WindowsPath(string absolutePath)
    {
        return absolutePath.StartsWith(@"\\", StringComparison.Ordinal)
            ? @"\\?\UNC\" + absolutePath.Substring(2)
            : @"\\?\" + absolutePath;
    }

    private static void StartGame(string directory)
    {
        string game = Path.Combine(directory, "game");
        // Keep Windows quoting exactly as supplied after the executable name.
        string commandLine = Environment.CommandLine.TrimStart();
        int end = commandLine[0] == '"' ? commandLine.IndexOf('"', 1) + 1
            : commandLine.IndexOfAny(new[] { ' ', '\t' });
        string arguments = end > 0 ? commandLine.Substring(end) : "";
        var startInfo = new ProcessStartInfo(Path.Combine(game, @"engine\Godot.exe"),
            "--path \"" + game + "\"" + (arguments.Length > 0 ? " " + arguments : ""))
        {
            WorkingDirectory = game,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        using (Process.Start(startInfo)) { }
    }

    private void Unpack(IProgress<int> updates, CancellationToken token)
    {
        string parent = Path.GetDirectoryName(destination);
        string scratch = Path.Combine(parent, ".extract-" + Guid.NewGuid().ToString("N"));
        string prefix = scratch + Path.DirectorySeparatorChar;
        Directory.CreateDirectory(WindowsPath(scratch));
        try
        {
            using (var payload = new PayloadStream(File.OpenRead(executable), payloadOffset, payloadLength))
            using (var archive = new ZipArchive(payload, ZipArchiveMode.Read))
            {
                long total = 0;
                foreach (ZipArchiveEntry entry in archive.Entries) total += entry.Length;
                byte[] buffer = new byte[128 * 1024];
                long completed = 0;
                int last = -1;
                foreach (ZipArchiveEntry entry in archive.Entries)
                {
                    token.ThrowIfCancellationRequested();
                    string path = Path.GetFullPath(Path.Combine(scratch, entry.FullName));
                    if (!path.StartsWith(prefix, StringComparison.OrdinalIgnoreCase) || entry.Name.Length == 0)
                        throw new InvalidDataException("Érvénytelen fájlútvonal a játékcsomagban.");
                    Directory.CreateDirectory(WindowsPath(Path.GetDirectoryName(path)));
                    using (var input = entry.Open())
                    using (var output = new FileStream(WindowsPath(path), FileMode.CreateNew, FileAccess.Write))
                    {
                        int count;
                        while ((count = input.Read(buffer, 0, buffer.Length)) != 0)
                        {
                            token.ThrowIfCancellationRequested();
                            output.Write(buffer, 0, count);
                            completed += count;
                        }
                    }
                    int percent = (int)(100 * completed / Math.Max(1L, total));
                    if (percent != last) updates.Report(last = percent);
                }
            }
            File.WriteAllText(WindowsPath(Path.Combine(scratch, "ready")), "World Conquest\r\n");
            if (!IsReady(scratch)) throw new InvalidDataException("A játékcsomagból szükséges fájlok hiányoznak.");
            token.ThrowIfCancellationRequested();
            using (var mutex = new Mutex(false, @"Local\WorldConquest-" + Path.GetFileName(destination)))
            {
                try { mutex.WaitOne(); }
                catch (AbandonedMutexException) { }
                try
                {
                    if (!IsReady(destination))
                    {
                        if (Directory.Exists(WindowsPath(destination)))
                            Directory.Move(WindowsPath(destination), WindowsPath(destination + ".incomplete-" + Guid.NewGuid().ToString("N")));
                        Directory.Move(WindowsPath(scratch), WindowsPath(destination));
                    }
                }
                finally { mutex.ReleaseMutex(); }
            }
        }
        finally
        {
            if (Directory.Exists(WindowsPath(scratch))) Directory.Delete(WindowsPath(scratch), true);
        }
    }

    private sealed class PayloadStream : Stream
    {
        private readonly FileStream source;
        private readonly long offset;
        private readonly long length;

        internal PayloadStream(FileStream source, long offset, long length)
        {
            this.source = source;
            this.offset = offset;
            this.length = length;
            source.Position = offset;
        }

        public override bool CanRead { get { return true; } }
        public override bool CanSeek { get { return true; } }
        public override bool CanWrite { get { return false; } }
        public override long Length { get { return length; } }
        public override long Position
        {
            get { return source.Position - offset; }
            set { Seek(value, SeekOrigin.Begin); }
        }

        public override int Read(byte[] buffer, int start, int count)
        {
            return source.Read(buffer, start, (int)Math.Min(count, Math.Max(0, length - Position)));
        }

        public override long Seek(long displacement, SeekOrigin origin)
        {
            long position = displacement;
            if (origin == SeekOrigin.Current) position += Position;
            if (origin == SeekOrigin.End) position += length;
            if (position < 0) throw new IOException("Érvénytelen hely a játékcsomagban.");
            source.Position = offset + position;
            return position;
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing) source.Dispose();
            base.Dispose(disposing);
        }

        public override void Flush() { }
        public override void SetLength(long value) { throw new NotSupportedException(); }
        public override void Write(byte[] buffer, int start, int count) { throw new NotSupportedException(); }
    }
}
