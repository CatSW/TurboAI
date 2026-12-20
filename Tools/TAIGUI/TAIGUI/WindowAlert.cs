// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;

namespace TAIGUI;

/// <summary>Makes the taskbar button of the window flash until the window comes to the foreground.</summary>
internal static class WindowAlert
{
    private const uint FlashTray = 0x00000002;            // FLASHW_TRAY
    private const uint FlashUntilForeground = 0x0000000C; // FLASHW_TIMERNOFG

    [StructLayout(LayoutKind.Sequential)]
    private struct FlashInfo
    {
        public uint Size;
        public IntPtr Window;
        public uint Flags;
        public uint Count;
        public uint Timeout;
    }

    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool FlashWindowEx(ref FlashInfo info);

    /// <summary>Does nothing when the window is already the active one.</summary>
    public static void Flash(Window window)
    {
        if (window.IsActive)
        {
            return;
        }

        IntPtr handle = new WindowInteropHelper(window).Handle;
        if (handle == IntPtr.Zero)
        {
            return;
        }

        var info = new FlashInfo
        {
            Size = (uint)Marshal.SizeOf<FlashInfo>(),
            Window = handle,
            Flags = FlashTray | FlashUntilForeground,
            Count = uint.MaxValue,
            Timeout = 0,
        };

        FlashWindowEx(ref info);
    }
}
