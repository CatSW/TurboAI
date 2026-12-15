// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public class AppInfoTests
{
    [Fact]
    public void Name_IsTaigui()
    {
        Assert.Equal("TAIGUI", AppInfo.Name);
    }
}
