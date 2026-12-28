tid: 7.2
## TO 7.4, 7.5
- Script: Tools/ContextBundler/Benchmarks/bench_contextbundler.py ; baseline: Tools/ContextBundler/Benchmarks/Baseline-net10.md
- Invocazione: python Tools/ContextBundler/Benchmarks/bench_contextbundler.py <exe> [--runs N] [--passes N] [--report F] [--outputs DIR] [--reference DIR] (default 30 run, 2 passate; exit 1 se output diversi)
- Publish baseline: dotnet publish ContextBundler/ContextBundler.csproj -c Release -r win-x64 -o artifacts/bench/publish-net10 (da Tools/ContextBundler)
- Output di riferimento net10 (non versionati): Tools/ContextBundler/artifacts/bench/reference-net10 ; se mancano, rigenerarli con l'exe net10 di bb203c9 e --outputs, stesso TEMP e stessa macchina
- Mediane ms (passata 1 / 2), testo: floor 70.7/70.3, small 73.7/73.8, medium 94.0/94.2, medium-git 102.2/102.0, large 417.3/418.9
- Mediane ms (passata 1 / 2), base64: floor 70.4/70.4, small 74.1/74.1, medium 95.9/95.8, medium-git 103.5/103.6, large 438.8/439.0
- Exe net10 AOT win-x64: 2825216 byte
- Picco working set MiB (testo/base64): floor 12.6/12.6, small 14.2/14.5, medium 26.3/29.1, medium-git 26.3/29.1, large 111.3/164.8
- Rumore osservato: scarto fra mediane delle due passate massimo 0.5%
- Macchina: Ryzen 9 5900X, 63.9 GB, Windows 11 10.0.26300, SDK 11.0.101, Python 3.15.3
