// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Management;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Tasks;
using TAIGUI.Core;

namespace TAIGUI;

/// <summary>
/// Asks WMI (<c>Win32_Process</c>) whether a <c>python.exe</c> runs <c>from-llm-watcher.py</c>. When System.Management
/// cannot be used it falls back to the same query <c>aaa-startup-llm-session.cmd</c> runs through <c>powershell</c>.
/// </summary>
public sealed class WmiWatcherProbe : IWatcherProbe
{
    private static readonly TimeSpan PowerShellTimeout = TimeSpan.FromSeconds(15);

    private static readonly string PowerShellScript =
        $"if (Get-CimInstance Win32_Process -Filter \"Name='{WatcherProbeRules.ProcessImageName}'\" | " +
        $"Where-Object {{$_.CommandLine -like '*{WatcherProbeRules.ScriptName}*'}}) {{ exit 0 }} else {{ exit 1 }}";

    public Task<bool> IsWatcherRunningAsync(CancellationToken cancellationToken = default) =>
        Task.Run(() => ProbeAsync(cancellationToken), cancellationToken);

    private static async Task<bool> ProbeAsync(CancellationToken cancellationToken)
    {
        try
        {
            return QueryWmi(cancellationToken);
        }
        catch (Exception ex) when (ex is ManagementException or COMException or UnauthorizedAccessException
                                       or PlatformNotSupportedException or IOException or BadImageFormatException)
        {
            try
            {
                return await QueryPowerShellAsync(cancellationToken).ConfigureAwait(false);
            }
            catch (Exception inner) when (inner is Win32Exception or InvalidOperationException)
            {
                throw new WatcherProbeException("Neither WMI nor PowerShell could list the processes.", inner);
            }
        }
    }

    private static bool QueryWmi(CancellationToken cancellationToken)
    {
        using var searcher = new ManagementObjectSearcher(
            $"SELECT CommandLine FROM Win32_Process WHERE Name = '{WatcherProbeRules.ProcessImageName}'");
        using ManagementObjectCollection processes = searcher.Get();
        foreach (ManagementBaseObject process in processes)
        {
            using (process)
            {
                cancellationToken.ThrowIfCancellationRequested();
                if (WatcherProbeRules.IsWatcherCommandLine(process["CommandLine"] as string))
                {
                    return true;
                }
            }
        }

        return false;
    }

    private static async Task<bool> QueryPowerShellAsync(CancellationToken cancellationToken)
    {
        var startInfo = new ProcessStartInfo("powershell.exe")
        {
            UseShellExecute = false,
            CreateNoWindow = true,
        };
        startInfo.ArgumentList.Add("-NoProfile");
        startInfo.ArgumentList.Add("-Command");
        startInfo.ArgumentList.Add(PowerShellScript);

        using Process process = Process.Start(startInfo)
            ?? throw new InvalidOperationException("powershell.exe did not start.");
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeout.CancelAfter(PowerShellTimeout);

        try
        {
            await process.WaitForExitAsync(timeout.Token).ConfigureAwait(false);
        }
        catch (OperationCanceledException)
        {
            TryKill(process);
            if (cancellationToken.IsCancellationRequested)
            {
                throw;
            }

            throw new InvalidOperationException("powershell.exe did not answer in time.");
        }

        return process.ExitCode switch
        {
            0 => true,
            1 => false,
            int code => throw new InvalidOperationException($"powershell.exe exited with code {code}."),
        };
    }

    private static void TryKill(Process process)
    {
        try
        {
            process.Kill(entireProcessTree: true);
        }
        catch (Exception ex) when (ex is InvalidOperationException or Win32Exception)
        {
        }
    }
}
