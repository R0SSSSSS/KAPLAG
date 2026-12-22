using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace Kaplag
{
    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            bool test = args.Length == 1 && args[0] == "--smoke-test";
            if (test)
            {
                Application.ThreadException += (s, e) => {
                    Console.WriteLine("Window error: " + e.Exception.GetType().Name);
                    Environment.Exit(99);
                };
                Console.WriteLine("Kaplag smoke check started");
            }
            using (var window = new KaplagWindow(test))
            {
                Application.Run(window);
                if (test) Console.WriteLine("Kaplag window closed");
                return window.Result;
            }
        }
    }

    internal sealed class KaplagWindow : Form
    {
        void Checkpoint(string action)
        {
            if (test)
                Console.WriteLine("Kaplag test: " + action);
        }

        const string HomeUrl = "https://kaplag.vercel.app/";
        const string RuntimePage = "https://developer.microsoft.com/microsoft-edge/webview2/";
        readonly WebView2 browser = new WebView2 { Dock = DockStyle.Fill };
        readonly ToolStripButton back = new ToolStripButton("Back");
        readonly ToolStripButton forward = new ToolStripButton("Forward");
        readonly ToolStripButton refresh = new ToolStripButton("Reload");
        readonly ToolStripButton home = new ToolStripButton("Home");
        readonly ToolStripButton external = new ToolStripButton("Open in browser");
        readonly Label message = new Label { AutoSize = true, Padding = new Padding(12) };
        readonly Button retry = new Button { AutoSize = true, Text = "Try again", Visible = false };
        readonly FlowLayoutPanel status = new FlowLayoutPanel {
            Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown,
            Padding = new Padding(28), BackColor = Color.FromArgb(247, 248, 252)
        };
        readonly bool test;
        readonly string profile;
        readonly Timer startup = new Timer { Interval = 30000 };
        int step;
        public int Result { get; private set; }

        public KaplagWindow(bool smokeTest)
        {
            test = smokeTest;
            Result = test ? 1 : 0;
            profile = test ? Path.Combine(Path.GetTempPath(), "KaplagTest-" + Guid.NewGuid().ToString("N"))
                           : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                          "Kaplag", "BrowserData");
            Text = "Kaplag";
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            Font = new Font("Segoe UI", 10F);
            MinimumSize = new Size(480, 520);
            Size = new Size(1200, 860);
            StartPosition = FormStartPosition.CenterScreen;
            var bar = new ToolStrip {
                Dock = DockStyle.Top, GripStyle = ToolStripGripStyle.Hidden,
                BackColor = Color.White, ForeColor = Color.FromArgb(44, 43, 74),
                Font = new Font("Segoe UI", 9F), Padding = new Padding(6, 4, 6, 4),
                RenderMode = ToolStripRenderMode.System
            };
            back.Enabled = forward.Enabled = refresh.Enabled = home.Enabled = false;
            back.ToolTipText = "Back (Alt+Left)";
            forward.ToolTipText = "Forward (Alt+Right)";
            refresh.ToolTipText = "Reload (F5)";
            home.ToolTipText = "Kaplag home (Alt+Home)";
            external.Alignment = ToolStripItemAlignment.Right;
            back.Click += (s,e) => { if (browser.CanGoBack) browser.GoBack(); };
            forward.Click += (s,e) => { if (browser.CanGoForward) browser.GoForward(); };
            refresh.Click += (s,e) => { if (browser.Visible) browser.Reload(); else GoHome(); };
            home.Click += (s,e) => GoHome();
            external.Click += (s,e) => OpenOutside(HomeUrl);
            retry.Click += (s,e) => { if (browser.CoreWebView2 == null) StartBrowser(); else GoHome(); };
            bar.Items.AddRange(new ToolStripItem[] { back, forward, refresh, home, external });
            message.Text = "Opening Kaplag…";
            status.Controls.Add(message);
            status.Controls.Add(retry);
            Controls.Add(status);
            Controls.Add(browser);
            startup.Tick += (s,e) => {
                startup.Stop();
                if (IsDisposed) return;
                browser.CoreWebView2?.Stop();
                Failure("Kaplag is taking longer than expected. Check your internet connection and try again.");
            };
            FormClosed += (s,e) => startup.Dispose();
            Controls.Add(bar);
            Shown += (s,e) => StartBrowser();
        }

        static bool Trusted(string target)
        {
            return Uri.TryCreate(target, UriKind.Absolute, out var uri) &&
                   uri.Scheme == Uri.UriSchemeHttps && uri.IsDefaultPort &&
                   uri.Host == new Uri(HomeUrl).Host && uri.UserInfo.Length == 0;
        }

        void OpenOutside(string target)
        {
            try { Process.Start(new ProcessStartInfo(target) { UseShellExecute = true }); }
            catch (System.ComponentModel.Win32Exception)
            {
                MessageBox.Show(this, "No associated application was found. Check your Windows default apps.", "Kaplag");
            }
        }

        void Failure(string text)
        {
            startup.Stop();
            if (test) { Checkpoint(text); Result = 20 + step; BeginInvoke(new Action(Close)); return; }
            message.Text = text;
            browser.Visible = false;
            retry.Visible = status.Visible = true;
        }

        async void StartBrowser()
        {
            retry.Visible = false;
            message.Text = "Opening Kaplag…";
            try
            {
                Checkpoint("creating WebView2 environment");
                var environment = await CoreWebView2Environment.CreateAsync(null, profile);
                if (IsDisposed) return;
                await browser.EnsureCoreWebView2Async(environment);
                if (IsDisposed) return;
                Checkpoint("WebView2 ready");
                var core = browser.CoreWebView2;
                core.Settings.AreHostObjectsAllowed = false;
                core.Settings.IsWebMessageEnabled = false;
                core.Settings.IsPasswordAutosaveEnabled = false;
                core.Settings.IsGeneralAutofillEnabled = false;
                core.Settings.UserAgent += " KaplagDesktop/1.0";
                core.NavigationStarting += (s,e) => {
                    Checkpoint("navigation started; allowed = " + Trusted(e.Uri));
                    if (Trusted(e.Uri)) return;
                    e.Cancel = true;
                    if (e.IsUserInitiated && Uri.TryCreate(e.Uri, UriKind.Absolute, out var uri)
                        && uri.Scheme == "mailto" && !test)
                        OpenOutside(uri.AbsoluteUri);
                };
                core.FrameNavigationStarting += (s,e) => e.Cancel = !Trusted(e.Uri);
                core.NewWindowRequested += (s,e) => {
                    e.Handled = true;
                    if (e.IsUserInitiated && Trusted(e.Uri)) core.Navigate(e.Uri);
                };
                core.PermissionRequested += (s,e) => e.State = CoreWebView2PermissionState.Deny;
                core.HistoryChanged += (s,e) => {
                    back.Enabled = core.CanGoBack;
                    forward.Enabled = core.CanGoForward;
                };
                core.DocumentTitleChanged += (s,e) => Text = core.DocumentTitle;
                core.ProcessFailed += (s,e) => {
                    if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.BrowserProcessExited)
                        Failure("The browser stopped. Please reopen Kaplag.");
                };
                if (test)
                    core.DOMContentLoaded += (s,e) => Checkpoint("page content loaded");
                core.NavigationCompleted += Loaded;
                refresh.Enabled = home.Enabled = true;
                BeginInvoke(new Action(GoHome));
            }
            catch (WebView2RuntimeNotFoundException)
            {
                if (!test && MessageBox.Show(this, "Kaplag needs Microsoft Edge WebView2. Open Microsoft’s download page?",
                    "Kaplag", MessageBoxButtons.YesNo) == DialogResult.Yes) OpenOutside(RuntimePage);
                Failure("Install the WebView2 Runtime and reopen Kaplag.");
            }
            catch (Exception)
            {
                if (!IsDisposed) Failure("Kaplag could not start. Check WebView2 and restart the app.");
            }
        }

        void GoHome()
        {
            if (browser.CoreWebView2 == null) return;
            Checkpoint("requesting homepage");
            browser.Visible = true;
            if (status.Visible)
            {
                retry.Visible = false;
                message.Text = "Opening Kaplag…";
                startup.Start();
            }
            browser.CoreWebView2.Navigate(HomeUrl);
            Checkpoint("homepage requested");
        }

        async void Loaded(object sender, CoreWebView2NavigationCompletedEventArgs e)
        {
            Checkpoint("navigation step " + step + " " + e.WebErrorStatus);
            if (IsDisposed || e.WebErrorStatus == CoreWebView2WebErrorStatus.OperationCanceled) return;
            startup.Stop();
            if (!e.IsSuccess)
            {
                Failure("Kaplag could not load. Check your connection and try again.");
                return;
            }
            browser.Visible = true;
            status.Visible = false;
            browser.Focus();
            if (!test) return;
            // Release checks run with an empty, temporary profile and never submit credentials.
            try
            {
                var core = browser.CoreWebView2;
                if (!Trusted(core.Source)) { Failure("Unexpected site"); return; }
                string[] selectors = { ".hero h1", "form input[name=email]", "form input[name=username]" };
                var found = await core.ExecuteScriptAsync("!!document.querySelector('" + selectors[step] + "')");
                if (found != "true") { Failure("Missing page"); return; }
                Checkpoint("verified step " + step);
                if (step == 0) { step++; core.Navigate(HomeUrl + "login"); }
                else if (step == 1) { step++; core.Navigate(HomeUrl + "admin"); }
                else { Result = 0; BeginInvoke(new Action(Close)); }
            }
            catch (Exception) { if (!IsDisposed) Failure("Check failed"); }
        }

        protected override bool ProcessCmdKey(ref Message msg, Keys key)
        {
            switch (key)
            {
                case Keys.Alt | Keys.Left: back.PerformClick(); return true;
                case Keys.Alt | Keys.Right: forward.PerformClick(); return true;
                case Keys.Alt | Keys.Home: home.PerformClick(); return true;
                case Keys.F5:
                case Keys.Control | Keys.R: refresh.PerformClick(); return true;
            }
            return base.ProcessCmdKey(ref msg, key);
        }
    }
}
