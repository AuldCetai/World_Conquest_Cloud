// Windows x64, per-user only. Built with the .NET Framework compiler by package_installer.ps1.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("World Conquest Setup")]
[assembly: AssemblyProduct("World Conquest")]
[assembly: AssemblyVersion("2.50.0.0")]
[assembly: System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.7.2")]

internal static class Package
{
    internal const string Title = "World Conquest";
    internal const string Launcher = Title + ".exe";
    internal const string Uninstaller = "Uninstall.exe";
    internal const string Manifest = "installed-files.sha256";
    internal const string Link = Title + ".lnk";
    private const string RegistryKeyName = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\WorldConquest_v250";
    private const string Magic = "WCSET001";
    private const int Footer = 56;
    internal static readonly string Self = Application.ExecutablePath;
    private static readonly string[] Required = {
        Launcher, @"game\project.godot", @"game\engine\Godot.exe", @"game\bin\world_conquest.dll",
        @"game\.godot\extension_list.cfg", @"game\.godot\wc_packaged_assets"
    };
    private static long stub, length;
    private static byte[] expected;
    internal static long Size;
    internal static string UpgradeFrom;
    internal static string Backup;

    internal static void ReadHeader()
    {
        using (var file = File.OpenRead(Self))
        using (var reader = new BinaryReader(file)) {
            file.Seek(-Footer, SeekOrigin.End);
            if (Encoding.ASCII.GetString(reader.ReadBytes(8)) != Magic) throw Damaged();
            length = reader.ReadInt64();
            Size = reader.ReadInt64();
            expected = reader.ReadBytes(32);
            stub = file.Length - Footer - length;
            if (stub <= 0 || length <= 0 || Size <= 0) throw Damaged();
        }
    }

    private static InvalidDataException Damaged()
    {
        return new InvalidDataException("This setup file is incomplete or damaged. Please download it again.");
    }

    // Keep ZipArchive offsets relative to the embedded ZIP, without a second 800 MB temporary file.
    private sealed class Slice : Stream
    {
        readonly FileStream file;
        internal Slice(FileStream source) { file = source; Position = 0; }
        public override bool CanRead { get { return true; } }
        public override bool CanSeek { get { return true; } }
        public override bool CanWrite { get { return false; } }
        public override long Length { get { return length; } }
        public override long Position {
            get { return file.Position - stub; }
            set { if (value < 0 || value > length) throw Damaged(); file.Position = stub + value; }
        }
        public override int Read(byte[] data, int start, int count) {
            return file.Read(data, start, (int)Math.Min(count, length - Position));
        }
        public override long Seek(long n, SeekOrigin origin) {
            Position = (origin == SeekOrigin.Begin ? 0 : origin == SeekOrigin.End ? Length : Position) + n;
            return Position;
        }
        public override void Flush() { }
        public override void SetLength(long value) { throw new NotSupportedException(); }
        public override void Write(byte[] data, int start, int count) { throw new NotSupportedException(); }
    }

    private static string Relative(string name)
    {
        // Only the bundled launcher and its game tree can be installed or removed.
        string relative = name.Replace('/', '\\');
        if (relative != Launcher && !relative.StartsWith(@"game\", StringComparison.Ordinal) &&
            relative != "OLVASS_EL.txt" && relative != "OLVASD_EL.txt" && relative != "README.txt")
            throw Damaged();
        foreach (string part in relative.Split('\\')) {
            if (part.Length == 0 || part.EndsWith(".") || part.EndsWith(" ") ||
                part.IndexOfAny(Path.GetInvalidFileNameChars()) != -1) throw Damaged();
        }
        return relative;
    }

    private static string Hex(byte[] value) { return BitConverter.ToString(value).Replace("-", ""); }

    private static void CheckFreeSpace(string root)
    {
        if (root != UpgradeFrom && (Directory.Exists(root) || File.Exists(root)))
            throw new IOException("That location is already in use. Choose a new folder or uninstall the previous copy first.");
        var drive = new DriveInfo(Path.GetPathRoot(root));
        if (drive.AvailableFreeSpace < Size + 128 * 1024 * 1024)
            throw new IOException("There is not enough free space. Choose another drive.");
    }

    private static void RemoveEmptyDirectories(string root, HashSet<string> directories)
    {
        string[] names = new string[directories.Count];
        directories.CopyTo(names);
        Array.Sort(names, (a, b) => b.Length.CompareTo(a.Length));
        foreach (string name in names) {
            try { Directory.Delete(name, false); } catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
        try { Directory.Delete(root, false); } catch (IOException) { } catch (UnauthorizedAccessException) { }
    }

    // Test mode uses the identical extraction path. A null destination verifies the archive without writes.
    internal static void Extract(string target, IProgress<int> progress, CancellationToken token)
    {
        var created = new List<string>();
        var directories = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var names = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var records = new List<string>();
        byte[] buffer = new byte[128 * 1024];
        string stage = null;
        int previous = -1;
        if (target != null) CheckFreeSpace(target);
        using (var file = File.OpenRead(Self))
        using (var payload = new Slice(file))
        using (var sha = SHA256.Create()) {
            int read;
            while ((read = payload.Read(buffer, 0, buffer.Length)) > 0) {
                token.ThrowIfCancellationRequested();
                sha.TransformBlock(buffer, 0, read, null, 0);
                int percent = (int)(payload.Position * 12 / length);
                if (progress != null && previous != percent) progress.Report(previous = percent);
            }
            sha.TransformFinalBlock(buffer, 0, 0);
            if (Hex(expected) != Hex(sha.Hash)) throw Damaged();
            payload.Position = 0;
            using (var archive = new ZipArchive(payload, ZipArchiveMode.Read, true)) {
                long total = 0;
                foreach (var entry in archive.Entries) {
                    if (!entry.FullName.StartsWith(Title + "/", StringComparison.Ordinal)) throw Damaged();
                    if (entry.Name.Length == 0) continue;
                    string path = Relative(entry.FullName.Substring(Title.Length + 1));
                    if (!names.Add(path)) throw Damaged();
                    if (target != null && Path.Combine(target, path).Length > 245)
                        throw new IOException("Choose a shorter installation path.");
                    total = checked(total + entry.Length);
                }
                if (total != Size) throw Damaged();
                foreach (string name in Required) if (!names.Contains(name)) throw Damaged();
                if (target == null) return;
                string parent = Path.GetDirectoryName(target);
                string scratch = Path.Combine(parent, ".wc-" + Guid.NewGuid().ToString("N"));
                if (Directory.Exists(scratch)) throw new IOException("The temporary folder is already in use.");
                Directory.CreateDirectory(scratch);
                stage = scratch;
                try {
                    long completed = 0;
                    foreach (var entry in archive.Entries) {
                        token.ThrowIfCancellationRequested();
                        if (entry.Name.Length == 0) continue;
                        string relative = Relative(entry.FullName.Substring(Title.Length + 1));
                        string path = Path.Combine(stage, relative);
                        string dir = Path.GetDirectoryName(path);
                        if (dir != stage && directories.Add(dir)) {
                            Directory.CreateDirectory(dir);
                            while ((dir = Path.GetDirectoryName(dir)) != stage) directories.Add(dir);
                        }
                        sha.Initialize();
                        using (Stream source = entry.Open())
                        using (var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None, 65536)) {
                            created.Add(path);
                            while ((read = source.Read(buffer, 0, buffer.Length)) > 0) {
                                token.ThrowIfCancellationRequested();
                                output.Write(buffer, 0, read);
                                sha.TransformBlock(buffer, 0, read, null, 0);
                                completed += read;
                            }
                            if (output.Length != entry.Length) throw Damaged();
                        }
                        sha.TransformFinalBlock(buffer, 0, 0);
                        records.Add(Hex(sha.Hash) + "\t" + relative);
                        int percent = 12 + (int)(completed * 86 / Size);
                        if (progress != null && previous != percent) progress.Report(previous = percent);
                    }
                    if (completed != Size) throw Damaged();
                    // The uninstaller is just the small front end, never another full game archive.
                    string remover = Path.Combine(stage, Uninstaller);
                    file.Position = 0;
                    using (var output = new FileStream(remover, FileMode.CreateNew, FileAccess.Write)) {
                        created.Add(remover);
                        while (file.Position < stub) {
                            read = file.Read(buffer, 0, (int)Math.Min(buffer.Length, stub - file.Position));
                            if (read == 0) throw Damaged();
                            output.Write(buffer, 0, read);
                        }
                    }
                    string manifest = Path.Combine(stage, Manifest);
                    created.Add(manifest);
                    File.WriteAllLines(manifest, records, Encoding.UTF8);
                    token.ThrowIfCancellationRequested();
                    if (target == UpgradeFrom) {
                        if (Existing() != target || !File.Exists(Path.Combine(target, Manifest)) ||
                            (File.GetAttributes(target) & FileAttributes.ReparsePoint) != 0)
                            throw new IOException("The previous installation is no longer available.");
                        EnsureClosed(target);
                        // Preserve the entire old tree, including mods and untracked files. Existing
                        // shortcuts still point at the stable game path after the directory swap.
                        foreach (string record in File.ReadAllLines(Path.Combine(target, Manifest))) {
                            if (record.EndsWith("\t@desktop") || record.EndsWith("\t@programs"))
                                File.AppendAllText(manifest, record + Environment.NewLine);
                        }
                        Backup = target + " - backup " + DateTime.Now.ToString("yyyyMMdd-HHmmss");
                        Directory.Move(target, Backup);
                        try { Directory.Move(stage, target); }
                        catch { Directory.Move(Backup, target); throw; }
                    } else Directory.Move(stage, target);
                    stage = null;
                } finally {
                    if (stage != null) {
                        foreach (string path in created) {
                            try { File.Delete(path); } catch (IOException) { } catch (UnauthorizedAccessException) { }
                        }
                        RemoveEmptyDirectories(stage, directories);
                    }
                }
            }
        }
    }

    internal static string Existing()
    {
        using (var key = Registry.CurrentUser.OpenSubKey(RegistryKeyName)) {
            string root = key == null ? null : key.GetValue("InstallLocation") as string;
            if (String.IsNullOrWhiteSpace(root) || root.Length < 4 || !Path.IsPathRooted(root) ||
                Path.GetFullPath(root) != root || !File.Exists(Path.Combine(root, Uninstaller)) ||
                !File.Exists(Path.Combine(root, Manifest))) return null;
            return root;
        }
    }

    private static string Shortcut(string kind)
    {
        var folder = kind == "@desktop" ? Environment.SpecialFolder.DesktopDirectory : Environment.SpecialFolder.Programs;
        string directory = Environment.GetFolderPath(folder);
        if (String.IsNullOrWhiteSpace(directory)) throw new IOException("Windows could not locate the shortcut folder.");
        return Path.Combine(directory, Link);
    }

    private static string Digest(string path)
    {
        using (var file = File.OpenRead(path))
        using (var hash = SHA256.Create()) return Hex(hash.ComputeHash(file));
    }

    internal static string Register(string root, bool desktop, bool programs)
    {
        string note = "";
        foreach (string kind in new[] { "@desktop", "@programs" }) {
            if (!(kind == "@desktop" ? desktop : programs)) continue;
            try {
                string link = Shortcut(kind);
                if (File.Exists(link)) { note = "An existing shortcut was left untouched."; continue; }
                dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell", true));
                dynamic shortcut = shell.CreateShortcut(link);
                shortcut.TargetPath = Path.Combine(root, Launcher);
                shortcut.WorkingDirectory = root;
                shortcut.Description = Title;
                shortcut.IconLocation = Path.Combine(root, Uninstaller) + ",0";
                shortcut.Save();
                File.AppendAllText(Path.Combine(root, Manifest), Digest(link) + "\t" + kind + Environment.NewLine);
            } catch (Exception) { note = "A shortcut could not be created. Use the launcher in the game folder."; }
        }
        try {
            using (var key = Registry.CurrentUser.CreateSubKey(RegistryKeyName)) {
                key.SetValue("DisplayName", Title);
                key.SetValue("DisplayVersion", "250");
                key.SetValue("DisplayIcon", Path.Combine(root, Uninstaller) + ",0");
                key.SetValue("InstallLocation", root);
                key.SetValue("UninstallString", "\"" + Path.Combine(root, Uninstaller) + "\"");
                key.SetValue("EstimatedSize", (int)(Size / 1024));
                key.SetValue("NoModify", 1);
                key.SetValue("NoRepair", 1);
            }
        } catch (Exception) { note = "To remove the game later, open Uninstall.exe in the game folder."; }
        return note;
    }

    // Reject junctions and links. Uninstall only files recorded at install time that still match.
    private static bool SafeFile(string root, string path, HashSet<string> directories)
    {
        if (!File.Exists(path) || (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0) return false;
        string dir = Path.GetDirectoryName(path);
        while (dir != root) {
            if (dir == null || (File.GetAttributes(dir) & FileAttributes.ReparsePoint) != 0) return false;
            directories.Add(dir);
            dir = Path.GetDirectoryName(dir);
        }
        return true;
    }

    internal static void EnsureClosed(string root)
    {
        string engine = Path.Combine(root, @"game\engine\Godot.exe");
        if (SafeFile(root, engine, new HashSet<string>())) {
            try { using (File.Open(engine, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) { } }
            catch (IOException) { throw new IOException("Close the game before continuing."); }
        }
    }

    internal static void Uninstall(string root, IProgress<int> progress)
    {
        var directories = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        string manifest = Path.Combine(root, Manifest);
        if ((File.GetAttributes(root) & FileAttributes.ReparsePoint) != 0 || !SafeFile(root, manifest, directories))
            throw new IOException("The installation record is unavailable. Reinstall to a fresh folder.");
        var records = File.ReadAllLines(manifest);
        if (records.Length < Required.Length) throw Damaged();
        EnsureClosed(root);
        // Explorer can start this program with the game directory itself as the working directory.
        Environment.CurrentDirectory = Path.GetTempPath();
        bool registered = String.Equals(Existing(), root, StringComparison.OrdinalIgnoreCase);
        int previous = -1;
        for (int i = 0; i < records.Length; i++) {
            string[] parts = records[i].Split('\t');
            if (parts.Length != 2 || parts[0].Length != 64) throw new InvalidDataException("Invalid installation record.");
            if (parts[1] == "@desktop" || parts[1] == "@programs") {
                if (!registered) continue;
                string link = Shortcut(parts[1]);
                if (File.Exists(link) && (File.GetAttributes(link) & FileAttributes.ReparsePoint) == 0 &&
                    Digest(link) == parts[0]) File.Delete(link);
            } else {
                string path = Path.Combine(root, Relative(parts[1]));
                if (SafeFile(root, path, directories) && Digest(path) == parts[0]) File.Delete(path);
            }
            int percent = (i + 1) * 100 / records.Length;
            if (previous != percent) progress.Report(previous = percent);
        }
        if (String.Equals(Existing(), root, StringComparison.OrdinalIgnoreCase))
            Registry.CurrentUser.DeleteSubKey(RegistryKeyName, false);
        File.Delete(manifest);
        // Windows locks an active executable. Move just this front end to the user's temp
        // directory when it is on the same volume. Never recursively remove a game folder.
        string tmp = Path.GetTempPath();
        try {
            if (Path.GetDirectoryName(Self) == root &&
                String.Equals(Path.GetPathRoot(root), Path.GetPathRoot(tmp), StringComparison.OrdinalIgnoreCase))
                File.Move(Self, Path.Combine(tmp, "WorldConquest-" + Guid.NewGuid().ToString("N") + ".tmp"));
        } catch (IOException) { } catch (UnauthorizedAccessException) { }
        RemoveEmptyDirectories(root, directories);
    }
}

internal sealed class Installer : Form
{
    static readonly Color Ink = Color.FromArgb(15, 32, 34);
    static readonly Color Gold = Color.FromArgb(236, 190, 110);
    static readonly Color Cream = Color.FromArgb(250, 239, 213);
    static readonly Color Soft = Color.FromArgb(180, 195, 188);
    readonly CancellationTokenSource cancellation = new CancellationTokenSource();
    readonly Label heading, lead, detail, status;
    readonly TextBox path = new TextBox();
    readonly CheckBox desktop, start;
    readonly Button browse, primary, secondary;
    readonly Bitmap painting;
    readonly bool removing, updating;
    int percent = -1;
    bool running, finished;
    string root;

    [STAThread]
    static int Main(string[] args)
    {
        bool remove = String.Equals(Path.GetFileName(Package.Self), Package.Uninstaller, StringComparison.OrdinalIgnoreCase);
        try {
            if (!remove) Package.ReadHeader();
            if (args.Length == 1 && args[0] == "--verify" && !remove) {
                Package.Extract(null, null, CancellationToken.None);
                return 0;
            }
            if (args.Length == 2 && args[0] == "--test-extract" && !remove && Path.IsPathRooted(args[1])) {
                Package.Extract(Path.GetFullPath(args[1]).TrimEnd('\\'), null, CancellationToken.None);
                return 0;
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            using (var form = new Installer(remove)) {
                if (args.Length == 2 && args[0] == "--preview") {
                    // Materialize the native child controls for a noninteractive QA screenshot.
                    form.ShowInTaskbar = false;
                    form.Opacity = 0;
                    form.Show();
                    form.Update();
                    using (var bmp = new Bitmap(form.Width, form.Height)) {
                        form.DrawToBitmap(bmp, new Rectangle(0, 0, form.Width, form.Height));
                        using (var stream = new FileStream(args[1], FileMode.CreateNew, FileAccess.Write))
                            bmp.Save(stream, System.Drawing.Imaging.ImageFormat.Png);
                    }
                    return 0;
                }
                if (args.Length != 0) return 2;
                Application.Run(form);
            }
            return 0;
        } catch (Exception ex) {
            Console.Error.WriteLine(ex);
            if (args.Length == 0) MessageBox.Show(ex.Message, Package.Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }

    Label Caption(string text, int x, int y, int w, int h, float size, Color color, bool serif = false)
    {
        Label label = new Label { Text = text, AutoSize = false, UseMnemonic = false, ForeColor = color,
            Font = new Font(serif ? "Georgia" : "Segoe UI", size, FontStyle.Regular, GraphicsUnit.Pixel) };
        label.SetBounds(x, y, w, h);
        Controls.Add(label);
        return label;
    }

    CheckBox Option(string text, int top, bool enabled)
    {
        var box = new CheckBox { Text = text, Checked = enabled, FlatStyle = FlatStyle.Standard,
            ForeColor = Cream, BackColor = Ink, Cursor = Cursors.Hand };
        box.SetBounds(341, top, 392, 29);
        Controls.Add(box);
        return box;
    }

    Button ActionButton(string text, int x, int y, int w, int h, bool main = false)
    {
        var b = new Button { Text = text, BackColor = main ? Gold : Ink, ForeColor = main ? Ink : Cream,
            FlatStyle = FlatStyle.Flat, Cursor = Cursors.Hand, UseVisualStyleBackColor = false };
        b.FlatAppearance.BorderColor = main ? Gold : Color.FromArgb(100, 116, 105);
        b.FlatAppearance.MouseOverBackColor = main ? Color.FromArgb(255,215,146) : Color.FromArgb(30, 55, 55);
        b.FlatAppearance.MouseDownBackColor = main ? Color.FromArgb(212,159,79) : Color.FromArgb(39,62,62);
        b.SetBounds(x, y, w, h);
        Controls.Add(b);
        return b;
    }

    internal Installer(bool remove)
    {
        removing = remove;
        string existing = removing ? null : Package.Existing();
        updating = existing != null;
        Package.UpgradeFrom = existing;
        root = removing ? Path.GetDirectoryName(Package.Self) :
            existing ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", Package.Title);
        Text = "World Conquest" + (removing ? "  |  Uninstall" : "  |  Setup");
        Icon = Icon.ExtractAssociatedIcon(Package.Self);
        StartPosition = FormStartPosition.CenterScreen;
        AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        DoubleBuffered = true;
        BackColor = Ink;
        ForeColor = Cream;
        Font = new Font("Segoe UI", 15, FontStyle.Regular, GraphicsUnit.Pixel);
        ClientSize = new Size(800, 462);
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("Dawn.png"))
        using (var image = Image.FromStream(stream)) painting = new Bitmap(image);
        Caption("W O R L D   C O N Q U E S T     /     V 2 5 0", 338, 33, 435, 20, 12, Gold);
        heading = Caption(removing ? "Remove game" : updating ? "Update game" : "Install game",
                          334, 62, 436, 52, 36, Cream, true);
        lead = Caption(removing ? "Only installed files will be removed. Your saves and modified files will stay in place." :
            updating ? "Your current game folder will be kept next to the new copy as a dated backup." :
            "Choose a folder for the game. The engine is included and no extra downloads are needed.",
            338, 119, 420, 53, 15, Soft);
        path.BackColor = Color.FromArgb(24, 45, 46);
        path.ForeColor = Cream;
        path.BorderStyle = BorderStyle.FixedSingle;
        path.Font = new Font("Segoe UI", 15, FontStyle.Regular, GraphicsUnit.Pixel);
        path.Text = root;
        path.ReadOnly = removing || updating;
        path.SetBounds(341, 179, 416, 30);
        path.Select(root.Length,0);
        Controls.Add(path);
        browse = ActionButton("Browse", 660, 214, 97, 32);
        browse.Visible = !path.ReadOnly;
        browse.Click += delegate {
            using (var choice = new FolderBrowserDialog()) {
                choice.Description = "Choose a parent folder for World Conquest";
                if (choice.ShowDialog(this) == DialogResult.OK)
                    path.Text = Path.Combine(choice.SelectedPath, Package.Title);
            }
        };
        detail = Caption(removing ? "Custom files will be preserved." :
            String.Format(CultureInfo.InvariantCulture, "{0:0.00} GB required   ·   Windows x64", Math.Ceiling((Package.Size + 134217728L) / 10000000.0) / 100),
            338, 222, 315, 32, 13, Gold);
        start = Option("Add a Start menu shortcut", 265, true);
        desktop = Option("Add a desktop shortcut", 298, false);
        start.Visible = desktop.Visible = !removing && !updating;
        status = Caption(updating ? "Existing shortcuts will be kept." : "", 338, 270, 420, 76, 15, Soft);
        status.Visible = updating || removing;
        secondary = ActionButton("Cancel", 476, 384, 111, 44);
        primary = ActionButton(removing ? "Uninstall" : updating ? "Update" : "Install", 600, 384, 157, 44, true);
        primary.Font = new Font("Segoe UI", 16, FontStyle.Bold, GraphicsUnit.Pixel);
        primary.Click += Execute;
        secondary.Click += delegate { Close(); };
        CancelButton = secondary;
        if (!removing) AcceptButton = primary;
        ActiveControl = removing ? secondary : primary;
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        Graphics g = e.Graphics;
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        var panel = new Rectangle(0, 0, 297, ClientSize.Height);
        int width = painting.Width * panel.Height / painting.Height;
        g.SetClip(panel);
        g.DrawImage(painting, new Rectangle((int)((panel.Width - width) * .90), 0, width, panel.Height));
        using (var shade = new LinearGradientBrush(new Rectangle(0, 174, panel.Width, 290), Color.Transparent, Color.FromArgb(248, 7, 21, 22), 90f))
            g.FillRectangle(shade, 0, 174, panel.Width, 290);
        using (var title = new Font("Georgia", 43, FontStyle.Regular, GraphicsUnit.Pixel))
        using (var light = new SolidBrush(Cream))
        using (var gold = new SolidBrush(Gold)) {
            g.DrawString("World", title, light, 20, 301);
            g.DrawString("Conquest", title, light, 20, 350);
            g.FillRectangle(gold, 29, 422, 62, 2);
            g.FillRectangle(gold, panel.Width - 1, 0, 1, panel.Height);
        }
        g.ResetClip();
        using (var pen = new Pen(Color.FromArgb(57, 78, 75))) g.DrawLine(pen, 341, 359, 757, 359);
        if (percent >= 0) {
            using (var track = new SolidBrush(Color.FromArgb(44, 71, 68)))
            using (var fill = new SolidBrush(Gold)) {
                g.FillRectangle(track, 341, 345, 416, 5);
                g.FillRectangle(fill, 341, 345, percent * 416 / 100, 5);
            }
        }
    }

    void Report(int value)
    {
        if (!running || IsDisposed) return;
        percent = value;
        status.Text = (removing ? "Removing game files" : value < 12 ? "Verifying the package" : "Installing game files") +
            "   " + value + "%";
        Invalidate(new Rectangle(340, 344, 420, 8));
    }

    async void Execute(object sender, EventArgs args)
    {
        if (running) return;
        if (finished) {
            if (!removing) {
                try { Process.Start(new ProcessStartInfo(Path.Combine(root, Package.Launcher)) { WorkingDirectory = root }); }
                catch (Exception ex) { MessageBox.Show(this, ex.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Error); return; }
            }
            Close();
            return;
        }
        try {
            if (!removing && !updating) {
                string dest = path.Text.Trim();
                if (dest.Length < 4 || dest[1] != ':' || dest[2] != '\\')
                    throw new IOException("Choose a local folder using Browse.");
                root = Path.GetFullPath(dest).TrimEnd('\\');
                if (root.Length < 4) throw new IOException("Choose a folder, not the drive root.");
                path.Text = root;
            }
            if (updating) Package.EnsureClosed(root);
            running = true;
            primary.Enabled = browse.Enabled = path.Enabled = false;
            secondary.Enabled = !removing;
            desktop.Visible = start.Visible = false;
            status.Visible = true;
            heading.Text = removing ? "Uninstalling" : updating ? "Updating" : "Installing";
            lead.Text = "You can leave this window open while setup finishes.";
            Report(0);
            var progress = new Progress<int>(Report);
            if (removing) await Task.Run(() => Package.Uninstall(root, progress));
            else await Task.Run(() => Package.Extract(root, progress, cancellation.Token));
            string note = removing ? "" : Package.Register(root, !updating && desktop.Checked, !updating && start.Checked);
            percent = 100;
            Invalidate();
            heading.Text = removing ? "Game removed" : "Ready to play";
            lead.Text = removing ? "Any saves and modified files have been preserved." :
                "World Conquest is installed. You can play now or start the game later from this folder.";
            detail.Text = removing ? (Directory.Exists(root) ? "Files remaining in the folder were kept." : "") : Package.Launcher;
            status.Text = note.Length > 0 ? note : updating ? "Previous version saved in " + Package.Backup : "";
            primary.Text = removing ? "Finish" : "Play";
            secondary.Text = "Close";
            secondary.Visible = !removing;
            path.Enabled = true;
            path.ReadOnly = true;
            browse.Visible = false;
            finished = true;
        } catch (OperationCanceledException) {
            running = false;
            Close();
        } catch (Exception ex) {
            MessageBox.Show(this, ex.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
            if (cancellation.IsCancellationRequested) { running = false; Close(); return; }
            percent = -1;
            heading.Text = removing ? "Remove game" : updating ? "Update game" : "Install game";
            lead.Text = "Resolve the issue and try again, or close setup.";
            desktop.Visible = start.Visible = !removing && !updating;
            status.Visible = false;
            browse.Enabled = path.Enabled = true;
            Invalidate();
        } finally {
            running = false;
            if (!IsDisposed) primary.Enabled = secondary.Enabled = true;
        }
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (running) {
            e.Cancel = true;
            if (!removing) {
                cancellation.Cancel();
                secondary.Enabled = false;
                lead.Text = "Cancelling and cleaning up temporary files...";
            }
        }
        base.OnFormClosing(e);
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) { if (painting != null) painting.Dispose(); cancellation.Dispose(); }
        base.Dispose(disposing);
    }
}
