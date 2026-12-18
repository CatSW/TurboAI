// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public sealed class ApprovalPolicyTests
{
    private const long Max = 25L * 1024 * 1024;

    [Theory]
    [InlineData(ApprovalMode.OneClick)]
    [InlineData(ApprovalMode.Autopilot)]
    public void Unknown_is_pass_through_in_every_mode(ApprovalMode mode)
    {
        Assert.Equal(ApprovalDecision.PassThrough, ApprovalPolicy.Decide(ArtifactKind.Unknown, mode, true, 10));
        Assert.Equal(ApprovalDecision.PassThrough, ApprovalPolicy.Decide(ArtifactKind.Unknown, mode, false, Max + 1));
    }

    [Theory]
    [InlineData(ArtifactKind.ContextRequest)]
    [InlineData(ArtifactKind.FromLlmZip)]
    [InlineData(ArtifactKind.FromLlmScript)]
    [InlineData(ArtifactKind.FromCScript)]
    public void Disallowed_host_is_rejected(ArtifactKind kind)
    {
        Assert.Equal(ApprovalDecision.Reject, ApprovalPolicy.Decide(kind, ApprovalMode.OneClick, false, 10));
        Assert.Equal(ApprovalDecision.Reject, ApprovalPolicy.Decide(kind, ApprovalMode.Autopilot, false, 10));
    }

    [Theory]
    [InlineData(ArtifactKind.ContextRequest)]
    [InlineData(ArtifactKind.FromLlmZip)]
    [InlineData(ArtifactKind.FromLlmScript)]
    [InlineData(ArtifactKind.FromCScript)]
    public void Oversized_is_rejected_and_the_limit_itself_is_accepted(ArtifactKind kind)
    {
        Assert.Equal(ApprovalDecision.Reject, ApprovalPolicy.Decide(kind, ApprovalMode.Autopilot, true, Max + 1));
        Assert.NotEqual(ApprovalDecision.Reject, ApprovalPolicy.Decide(kind, ApprovalMode.OneClick, true, Max));
    }

    [Fact]
    public void Unknown_size_is_not_rejected()
    {
        Assert.Equal(ApprovalDecision.AutoApprove, ApprovalPolicy.Decide(ArtifactKind.ContextRequest, ApprovalMode.OneClick, true, -1));
    }

    [Fact]
    public void Custom_limit_is_honoured()
    {
        Assert.Equal(ApprovalDecision.Reject, ApprovalPolicy.Decide(ArtifactKind.FromLlmZip, ApprovalMode.OneClick, true, 101, 100));
        Assert.Equal(ApprovalDecision.AskUser, ApprovalPolicy.Decide(ArtifactKind.FromLlmZip, ApprovalMode.OneClick, true, 100, 100));
    }

    [Theory]
    [InlineData(ApprovalMode.OneClick)]
    [InlineData(ApprovalMode.Autopilot)]
    public void Context_request_is_auto_approved_in_every_mode(ApprovalMode mode)
    {
        Assert.Equal(ApprovalDecision.AutoApprove, ApprovalPolicy.Decide(ArtifactKind.ContextRequest, mode, true, 100));
    }

    [Theory]
    [InlineData(ArtifactKind.FromLlmZip)]
    [InlineData(ArtifactKind.FromLlmScript)]
    [InlineData(ArtifactKind.FromCScript)]
    public void Executable_artifacts_ask_in_one_click_and_auto_approve_in_autopilot(ArtifactKind kind)
    {
        Assert.Equal(ApprovalDecision.AskUser, ApprovalPolicy.Decide(kind, ApprovalMode.OneClick, true, 100));
        Assert.Equal(ApprovalDecision.AutoApprove, ApprovalPolicy.Decide(kind, ApprovalMode.Autopilot, true, 100));
    }

    [Fact]
    public void Default_mode_is_one_click()
    {
        Assert.Equal(ApprovalMode.OneClick, default(ApprovalMode));
    }

    [Theory]
    [InlineData("https://claude.ai/chat/1", "claude.ai", true)]
    [InlineData("https://CLAUDE.AI/chat/1", "claude.ai", true)]
    [InlineData("http://127.0.0.1:5000/", "127.0.0.1", true)]
    [InlineData("https://evil.example/claude.ai", "claude.ai", false)]
    [InlineData("https://sub.claude.ai/", "claude.ai", false)]
    [InlineData("file:///C:/x.html", "claude.ai", false)]
    [InlineData("about:blank", "claude.ai", false)]
    [InlineData("", "claude.ai", false)]
    [InlineData(null, "claude.ai", false)]
    public void IsHostAllowed_matches_the_exact_host(string? source, string allowed, bool expected)
    {
        Assert.Equal(expected, ApprovalPolicy.IsHostAllowed(source, new[] { allowed }));
    }

    [Fact]
    public void IsHostAllowed_is_false_without_hosts()
    {
        Assert.False(ApprovalPolicy.IsHostAllowed("https://claude.ai/", null));
        Assert.False(ApprovalPolicy.IsHostAllowed("https://claude.ai/", System.Array.Empty<string>()));
    }
}
