# Aggregate over machines

8 machines; refs: ['8b8468042b7172aeb721f832ef6beef56ab814ac']; disturbed rounds kept (--include-disturbed): 0 of 8.

Ratio = the platform's median on a machine divided by the fastest main entry on that machine (passing runs, undisturbed rounds); then median (min–max) across machines. Absolute: median (min–max) across machines of the per-machine medians.


### asset  1 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.06 (1.79–2.75) | 0.0845 (0.0704–0.111) |
| dotnet | extra-dynpgo-off | 8 | 2.92 (2.8–3.71) | 0.119 (0.0989–0.129) |
| dotnet | main | 8 | 2.96 (2.72–3.89) | 0.12 (0.099–0.131) |
| incumbent | main | 8 | 1.23 (1.04–2.1) | 0.0487 (0.0417–0.0684) |
| julia | main | 8 | 1 (1–1) | 0.0385 (0.0326–0.046) |
| mojo | main | 8 | 2.9 (2.26–3.32) | 0.105 (0.0872–0.139) |
| rust | main | 8 | 1.45 (1.27–1.84) | 0.0578 (0.0515–0.0658) |

### asset  1 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.49 (1.42–1.87) | 0.353 (0.292–0.477) |
| dotnet | extra-dynpgo-off | 8 | 1.97 (1.64–2.23) | 0.479 (0.381–0.504) |
| dotnet | main | 8 | 1.98 (1.84–2.07) | 0.468 (0.386–0.518) |
| incumbent | main | 8 | 1.01 (1–1.13) | 0.242 (0.206–0.277) |
| julia | main | 8 | 2.46 (1.94–2.58) | 0.564 (0.465–0.626) |
| mojo | main | 8 | 1.84 (1.76–2.58) | 0.445 (0.361–0.589) |
| rust | main | 8 | 1 (1–1.25) | 0.243 (0.21–0.258) |

### asset  1 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.4 (1.4–1.41) | 26.0 (25.9–26.1) |
| dotnet | extra-dynpgo-off | 8 | 3.29 (3.27–3.34) | 60.8 (60.7–62.0) |
| dotnet | main | 8 | 3.3 (3.24–3.36) | 61.3 (59.8–62.4) |
| incumbent | main | 8 | 1.49 (1.48–1.5) | 27.6 (27.5–27.7) |
| julia | main | 8 | 15.8 (15.6–15.8) | 292 (291–292) |
| mojo | main | 8 | 1.47 (1.46–1.49) | 27.2 (27.1–27.4) |
| rust | main | 8 | 1 (1–1) | 18.5 (18.4–18.6) |

### asset  1 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.09 (1.86–2.56) | 0.0811 (0.0618–0.107) |
| dotnet | extra-dynpgo-off | 8 | 2.3 (2.04–2.82) | 0.0896 (0.0723–0.0979) |
| dotnet | main | 8 | 2.28 (2.08–2.86) | 0.091 (0.0747–0.104) |
| incumbent | main | 8 | 1.21 (1.07–1.57) | 0.047 (0.0413–0.0534) |
| julia | main | 8 | 1 (1–1) | 0.0356 (0.0312–0.0472) |
| mojo | main | 8 | 2.66 (2.06–3.26) | 0.0991 (0.0767–0.13) |
| rust | main | 8 | 1.38 (1.2–1.76) | 0.0549 (0.0458–0.0588) |

### myga shipped 1 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.85 (1.72–2.23) | 0.00641 (0.00517–0.00931) |
| dotnet | extra-dynpgo-off | 8 | 13.4 (11.8–14.9) | 0.0489 (0.0352–0.0554) |
| dotnet | main | 8 | 15.9 (14.4–20.9) | 0.058 (0.0429–0.0746) |
| incumbent | main | 8 | 1 (1–1) | 0.00351 (0.00299–0.00418) |
| julia | main | 8 | 1.51 (1.31–1.69) | 0.0054 (0.00454–0.0063) |
| mojo | main | 8 | 2.46 (2.18–3.08) | 0.00822 (0.00677–0.012) |
| rust | main | 8 | 1.24 (1.09–1.62) | 0.00457 (0.00342–0.00654) |

### myga shipped 1 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.65 (1.45–1.95) | 0.0329 (0.0259–0.0449) |
| dotnet | extra-dynpgo-off | 8 | 7.66 (6.01–9.1) | 0.164 (0.12–0.175) |
| dotnet | main | 8 | 8.15 (7.03–9.64) | 0.173 (0.13–0.205) |
| incumbent | main | 8 | 26.4 (20.8–31.1) | 0.522 (0.434–0.605) |
| julia | main | 8 | 16.0 (12.6–17.6) | 0.325 (0.255–0.368) |
| mojo | main | 8 | 2.37 (1.55–2.77) | 0.0454 (0.0374–0.0608) |
| rust | main | 8 | 1 (1–1) | 0.0201 (0.016–0.0291) |

### myga shipped 1 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.31 (1.6–3.56) | 12.4 (11.8–17.9) |
| dotnet | extra-dynpgo-off | 8 | 7.25 (5.56–8.41) | 41.0 (40.4–41.5) |
| dotnet | main | 8 | 7.72 (5.93–8.93) | 43.7 (42.7–43.9) |
| incumbent | main | 8 | 17.5 (13.3–20.1) | 98.0 (97.9–99.1) |
| julia | main | 8 | 45.0 (33.6–52.1) | 254 (248–257) |
| mojo | main | 8 | 2.14 (1.6–2.51) | 12.0 (11.8–12.3) |
| rust | main | 8 | 1 (1–1) | 5.69 (4.89–7.39) |

### myga shipped 1 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.56 (1.4–1.92) | 0.00491 (0.0039–0.00696) |
| dotnet | extra-dynpgo-off | 8 | 4.49 (4.27–5.13) | 0.0154 (0.012–0.0172) |
| dotnet | main | 8 | 4.36 (4.18–5.2) | 0.0148 (0.0122–0.0172) |
| incumbent | main | 8 | 1.07 (1–1.21) | 0.00354 (0.00303–0.00418) |
| julia | main | 8 | 1.59 (1.47–1.63) | 0.00534 (0.00425–0.00592) |
| mojo | main | 8 | 2.01 (1.81–2.78) | 0.00662 (0.00551–0.0111) |
| rust | main | 8 | 1 (1–1.4) | 0.00331 (0.00276–0.00508) |

### myga timing11200 1 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.35 (1.24–1.45) | 3.22 (2.67–3.92) |
| dotnet | extra-dynpgo-off | 8 | 2.46 (2.36–2.71) | 5.87 (5.12–7.01) |
| dotnet | main | 8 | 2.04 (1.9–2.27) | 5.01 (4.29–5.61) |
| incumbent | main | 8 | 1 (1–1.05) | 2.36 (1.96–2.99) |
| julia | main | 8 | 1.47 (1.37–1.56) | 3.37 (2.87–4.25) |
| mojo | main | 8 | 2.39 (2.18–3.41) | 5.62 (4.68–9.72) |
| rust | main | 8 | 1.01 (1–1.23) | 2.54 (2.1–2.85) |

### myga timing11200 1 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.33 (1.19–1.42) | 12.6 (10.7–15.6) |
| dotnet | extra-dynpgo-off | 8 | 2.14 (1.99–2.17) | 19.6 (17.1–24.8) |
| dotnet | main | 8 | 1.52 (1.43–1.61) | 14.6 (12.8–18.2) |
| incumbent | main | 8 | 1.11 (1–1.19) | 10.7 (8.68–12.8) |
| julia | main | 8 | 1.45 (1.34–1.51) | 13.8 (11.8–17.4) |
| mojo | main | 8 | 2.35 (2.21–3.32) | 22.4 (18.4–38.3) |
| rust | main | 8 | 1 (1–1.06) | 9.9 (8.1–11.5) |

### myga timing11200 1 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.62 (2.54–2.64) | 22.8 (22.6–23.0) |
| dotnet | extra-dynpgo-off | 8 | 6.57 (6.49–6.66) | 57.6 (57.4–57.8) |
| dotnet | main | 8 | 6.36 (6.25–6.45) | 55.6 (55.4–55.9) |
| incumbent | main | 8 | 14.1 (13.9–14.2) | 123 (123–124) |
| julia | main | 8 | 29.7 (29.3–30.1) | 260 (258–261) |
| mojo | main | 8 | 3.49 (3.44–3.52) | 30.5 (30.4–30.6) |
| rust | main | 8 | 1 (1–1) | 8.74 (8.66–8.9) |

### myga timing11200 1 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.32 (1.22–1.49) | 3.04 (2.54–3.82) |
| dotnet | extra-dynpgo-off | 8 | 2.03 (1.88–2.19) | 4.5 (3.95–5.86) |
| dotnet | main | 8 | 1.33 (1.28–1.43) | 3.01 (2.68–3.9) |
| incumbent | main | 8 | 1.02 (1–1.11) | 2.37 (1.96–2.88) |
| julia | main | 8 | 1.42 (1.38–1.55) | 3.26 (2.81–4.15) |
| mojo | main | 8 | 2.46 (2.19–3.33) | 5.45 (4.52–9.37) |
| rust | main | 8 | 1 (1–1.09) | 2.35 (2–2.82) |

### myga timing11200 4 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.4 (1.31–1.65) | 0.911 (0.757–1.12) |
| dotnet | extra-dynpgo-off | 8 | 2.82 (2.61–3.35) | 1.86 (1.74–2.27) |
| dotnet | main | 8 | 2.51 (2–3.35) | 1.69 (1.54–1.79) |
| incumbent | main | 8 | 1 (1–1.12) | 0.686 (0.535–0.942) |
| julia | main | 8 | 1.51 (1.35–1.71) | 0.99 (0.799–1.17) |
| mojo | main | 8 | 2.52 (2.2–3.19) | 1.64 (1.2–2.69) |
| rust | main | 8 | 1 (1–1.07) | 0.674 (0.553–0.843) |

### myga timing11200 4 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.26 (1.16–1.45) | 3.34 (2.81–4.16) |
| dotnet | extra-dynpgo-off | 8 | 2.24 (2.12–2.72) | 6.08 (5.6–7.65) |
| dotnet | main | 8 | 1.76 (1.48–2.05) | 4.66 (4.17–5.57) |
| incumbent | main | 8 | 1.41 (1.19–1.53) | 3.75 (3.02–5.1) |
| julia | main | 8 | 1.56 (1.49–1.7) | 4.25 (3.49–5.12) |
| mojo | main | 8 | 2.42 (2.12–3.09) | 6.64 (4.95–10.3) |
| rust | main | 8 | 1 (1–1) | 2.73 (2.34–3.33) |

### myga timing11200 4 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.42 (2.13–3.21) | 26.3 (22.9–35.2) |
| dotnet | extra-dynpgo-off | 8 | 5.27 (5.15–5.32) | 57.1 (56.9–57.5) |
| dotnet | main | 8 | 5.1 (4.99–5.2) | 55.4 (55.0–55.9) |
| incumbent | main | 8 | 40.0 (39.2–40.2) | 433 (432–434) |
| julia | main | 8 | 25.2 (24.8–25.5) | 273 (272–275) |
| mojo | main | 8 | 17.0 (16.7–17.2) | 185 (184–185) |
| rust | main | 8 | 1 (1–1) | 10.8 (10.8–11.0) |

### myga timing11200 4 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.26 (1.2–1.32) | 0.788 (0.68–1) |
| dotnet | extra-dynpgo-off | 8 | 2.03 (1.87–2.72) | 1.35 (1.14–1.66) |
| dotnet | main | 8 | 1.36 (1.25–1.77) | 0.872 (0.749–1.17) |
| incumbent | main | 8 | 1.01 (1–1.1) | 0.653 (0.535–0.881) |
| julia | main | 8 | 1.46 (1.32–1.6) | 0.914 (0.771–1.13) |
| mojo | main | 8 | 2.38 (2.25–3.11) | 1.57 (1.22–2.46) |
| rust | main | 8 | 1 (1–1.21) | 0.666 (0.537–0.798) |

### unseen shipped 1 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.91 (1.57–2.41) | 0.00653 (0.00569–0.00861) |
| dotnet | extra-dynpgo-off | 8 | 12.0 (9.92–13.7) | 0.0428 (0.033–0.0537) |
| dotnet | main | 8 | 15.0 (10.6–20.4) | 0.0483 (0.0421–0.0668) |
| incumbent | main | 8 | 1 (1–1.35) | 0.00374 (0.00277–0.0047) |
| julia | main | 8 | 1.74 (1.31–2.16) | 0.00615 (0.00445–0.00834) |
| mojo | main | 8 | 2.43 (1.52–4.32) | 0.00773 (0.00604–0.013) |
| rust | main | 8 | 1.17 (1–1.36) | 0.00411 (0.00332–0.00503) |

### unseen shipped 1 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.79 (1.39–2.03) | 0.0319 (0.029–0.0382) |
| dotnet | extra-dynpgo-off | 8 | 7.37 (6.32–8.42) | 0.143 (0.112–0.175) |
| dotnet | main | 8 | 8.2 (6.15–9.8) | 0.142 (0.125–0.201) |
| incumbent | main | 8 | 26.1 (22.5–31.1) | 0.49 (0.441–0.54) |
| julia | main | 8 | 17.4 (15.8–21.5) | 0.344 (0.27–0.399) |
| mojo | main | 8 | 2.19 (1.68–3.42) | 0.0399 (0.034–0.0637) |
| rust | main | 8 | 1 (1–1) | 0.0186 (0.0155–0.0209) |

### unseen shipped 1 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.47 (2.06–3.93) | 12.7 (12.5–21.6) |
| dotnet | extra-dynpgo-off | 8 | 8.06 (6.64–9.11) | 43.0 (41.2–43.7) |
| dotnet | main | 8 | 8.64 (7.52–9.97) | 46.6 (45.3–47.1) |
| incumbent | main | 8 | 17.8 (15.4–20.2) | 95.7 (95.6–95.8) |
| julia | main | 8 | 48.0 (40.9–55.2) | 257 (254–261) |
| mojo | main | 8 | 2.38 (2.07–2.73) | 12.8 (12.6–14.3) |
| rust | main | 8 | 1 (1–1) | 5.37 (4.73–6.2) |

### unseen shipped 1 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.74 (1.36–1.99) | 0.00474 (0.00397–0.00598) |
| dotnet | extra-dynpgo-off | 8 | 4.53 (3.66–4.96) | 0.0123 (0.0107–0.0164) |
| dotnet | main | 8 | 4.72 (3.54–5.46) | 0.0128 (0.0103–0.0181) |
| incumbent | main | 8 | 1.17 (1.02–1.85) | 0.00349 (0.00288–0.0044) |
| julia | main | 8 | 1.92 (1.73–2.72) | 0.00576 (0.00444–0.00796) |
| mojo | main | 8 | 2.1 (1.64–3.46) | 0.00603 (0.00478–0.0106) |
| rust | main | 8 | 1 (1–1) | 0.00295 (0.00238–0.00331) |

### unseen timing9000 1 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.36 (1.13–1.42) | 3.51 (2.71–4.33) |
| dotnet | extra-dynpgo-off | 8 | 2.57 (2.49–2.89) | 6.65 (5.52–8.78) |
| dotnet | main | 8 | 2.55 (2.34–2.97) | 6.46 (6.05–8.2) |
| incumbent | main | 8 | 1.15 (1–1.31) | 3.04 (2.46–3.57) |
| julia | main | 8 | 1.63 (1.48–1.97) | 4.03 (3.46–5.96) |
| mojo | main | 8 | 2.47 (2.22–3.13) | 6.41 (5.28–9.53) |
| rust | main | 8 | 1 (1–1.13) | 2.63 (2.14–3.43) |

### unseen timing9000 1 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.33 (1–1.45) | 13.5 (10.7–17.2) |
| dotnet | extra-dynpgo-off | 8 | 2.16 (1.75–2.5) | 22.3 (18.2–30.5) |
| dotnet | main | 8 | 1.74 (1.54–1.89) | 17.8 (15.5–23.3) |
| incumbent | main | 8 | 1.23 (1.12–1.36) | 13.3 (10.3–15.2) |
| julia | main | 8 | 1.61 (1.49–1.76) | 16.1 (14.2–21.4) |
| mojo | main | 8 | 2.5 (1.96–2.99) | 25.3 (21.0–36.5) |
| rust | main | 8 | 1 (1–1) | 10.4 (8.32–13.5) |

### unseen timing9000 1 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.63 (2.58–3.42) | 19.9 (19.7–26.1) |
| dotnet | extra-dynpgo-off | 8 | 7.57 (7.48–7.72) | 57.6 (57.6–58.1) |
| dotnet | main | 8 | 7.34 (7.23–7.46) | 55.8 (55.7–56.2) |
| incumbent | main | 8 | 13.8 (13.7–14.1) | 105 (105–105) |
| julia | main | 8 | 38.0 (37.5–38.7) | 289 (289–290) |
| mojo | main | 8 | 4.79 (4.75–4.89) | 36.5 (36.4–36.7) |
| rust | main | 8 | 1 (1–1) | 7.62 (7.46–7.71) |

### unseen timing9000 1 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.3 (1.14–1.45) | 3.17 (2.61–4.29) |
| dotnet | extra-dynpgo-off | 8 | 2.04 (1.84–2.4) | 4.98 (4.16–7.1) |
| dotnet | main | 8 | 1.48 (1.32–1.59) | 3.68 (3.06–4.61) |
| incumbent | main | 8 | 1.19 (1.14–1.29) | 3.03 (2.37–3.44) |
| julia | main | 8 | 1.61 (1.45–1.73) | 3.89 (3.34–5.1) |
| mojo | main | 8 | 2.53 (2.19–3) | 6.02 (5.15–8.87) |
| rust | main | 8 | 1 (1–1) | 2.46 (2.04–2.96) |

### unseen timing9000 4 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.22 (1–1.44) | 0.904 (0.764–1.23) |
| dotnet | extra-dynpgo-off | 8 | 2.87 (2.43–3.07) | 2.15 (1.83–2.45) |
| dotnet | main | 8 | 2.38 (2.25–3.73) | 1.98 (1.77–2.25) |
| incumbent | main | 8 | 1.18 (1–1.31) | 0.867 (0.686–1.15) |
| julia | main | 8 | 1.59 (1.33–1.9) | 1.22 (0.957–1.62) |
| mojo | main | 8 | 2.47 (1.91–3.31) | 1.92 (1.43–2.83) |
| rust | main | 8 | 1 (1–1.51) | 0.802 (0.603–1.29) |

### unseen timing9000 4 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.18 (1–1.41) | 3.54 (2.83–4.76) |
| dotnet | extra-dynpgo-off | 8 | 2.24 (1.79–2.51) | 6.45 (5.27–7.74) |
| dotnet | main | 8 | 1.73 (1.53–2.41) | 5.48 (4.76–6.1) |
| incumbent | main | 8 | 1.41 (1.21–1.69) | 4.27 (3.31–5.74) |
| julia | main | 8 | 1.75 (1.39–1.98) | 5.35 (4.27–6.59) |
| mojo | main | 8 | 2.45 (1.99–3.26) | 7.64 (5.63–11.1) |
| rust | main | 8 | 1 (1–1.3) | 3.15 (2.27–4.69) |

### unseen timing9000 4 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.96 (2.58–3.44) | 32.4 (28.7–37.7) |
| dotnet | extra-dynpgo-off | 8 | 6.82 (6.62–7) | 74.9 (73.4–76.6) |
| dotnet | main | 8 | 6.87 (6.53–7.08) | 75.7 (72.0–77.4) |
| incumbent | main | 8 | 37.5 (36.9–37.7) | 412 (411–413) |
| julia | main | 8 | 26.8 (26.4–26.9) | 294 (294–295) |
| mojo | main | 8 | 21.3 (20.9–21.4) | 234 (234–234) |
| rust | main | 8 | 1 (1–1) | 11.0 (10.9–11.2) |

### unseen timing9000 4 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.17 (1–1.37) | 0.804 (0.68–1.14) |
| dotnet | extra-dynpgo-off | 8 | 1.95 (1.59–2.22) | 1.36 (1.09–1.76) |
| dotnet | main | 8 | 1.36 (1.28–1.69) | 1.02 (0.837–1.17) |
| incumbent | main | 8 | 1.12 (1–1.34) | 0.83 (0.625–1.1) |
| julia | main | 8 | 1.64 (1.37–1.86) | 1.16 (0.915–1.41) |
| mojo | main | 8 | 2.43 (2.11–3.18) | 1.73 (1.37–2.62) |
| rust | main | 8 | 1 (1–1.25) | 0.725 (0.553–1.02) |

### va shipped 1 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.87 (1.3–2.36) | 0.0251 (0.0197–0.0321) |
| dotnet | extra-dynpgo-off | 8 | 7.32 (5.31–9.78) | 0.0957 (0.0781–0.114) |
| dotnet | main | 8 | 8.33 (6.17–9.91) | 0.111 (0.0918–0.121) |
| incumbent | main | 8 | 1.07 (1–1.61) | 0.016 (0.0102–0.0228) |
| julia | main | 8 | 4.32 (3.72–6.43) | 0.0594 (0.0486–0.0913) |
| mojo | main | 8 | 2.05 (1.63–3.14) | 0.0298 (0.0203–0.0378) |
| rust | main | 8 | 1 (1–1.65) | 0.0147 (0.0102–0.0193) |

### va shipped 1 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.79 (1.62–2.08) | 0.107 (0.0835–0.123) |
| dotnet | extra-dynpgo-off | 8 | 5.57 (5.28–6.33) | 0.324 (0.268–0.383) |
| dotnet | main | 8 | 6.15 (4.69–6.96) | 0.352 (0.295–0.408) |
| incumbent | main | 8 | 11.7 (9.86–13.0) | 0.678 (0.497–0.806) |
| julia | main | 8 | 9.81 (8.29–10.8) | 0.561 (0.463–0.738) |
| mojo | main | 8 | 2.23 (2.1–2.78) | 0.137 (0.0929–0.163) |
| rust | main | 8 | 1 (1–1) | 0.0579 (0.0435–0.0681) |

### va shipped 1 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.46 (2.44–2.87) | 44.2 (44.0–44.3) |
| dotnet | extra-dynpgo-off | 8 | 3.34 (3.31–3.85) | 60.1 (59.3–60.5) |
| dotnet | main | 8 | 3.49 (3.45–4.1) | 63.0 (62.2–63.2) |
| incumbent | main | 8 | 6.44 (6.41–7.51) | 116 (116–116) |
| julia | main | 8 | 15.7 (15.6–18.5) | 282 (281–286) |
| mojo | main | 8 | 1.53 (1.34–1.64) | 25.5 (24.1–29.4) |
| rust | main | 8 | 1 (1–1) | 18.0 (15.4–18.1) |

### va shipped 1 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.98 (1.63–3.04) | 0.0195 (0.0151–0.0246) |
| dotnet | extra-dynpgo-off | 8 | 5.17 (4.89–6.86) | 0.0485 (0.0406–0.0588) |
| dotnet | main | 8 | 5.76 (4.12–8.26) | 0.054 (0.0405–0.0663) |
| incumbent | main | 8 | 1.49 (1.31–1.72) | 0.0146 (0.0107–0.0166) |
| julia | main | 8 | 6.16 (4.75–8.22) | 0.0567 (0.0465–0.0925) |
| mojo | main | 8 | 2.38 (2.24–4.21) | 0.0256 (0.0174–0.0338) |
| rust | main | 8 | 1 (1–1) | 0.00955 (0.00758–0.0113) |

### va timing6647 1 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.65 (1.48–1.86) | 4.18 (3.7–4.7) |
| dotnet | extra-dynpgo-off | 8 | 2.93 (2.64–3.37) | 7.33 (6.24–8.91) |
| dotnet | main | 8 | 2.33 (2.04–2.55) | 5.66 (5.02–7) |
| incumbent | main | 8 | 1.43 (1.3–1.66) | 3.73 (2.79–4.15) |
| julia | main | 8 | 1.59 (1.45–1.7) | 3.97 (3.36–4.99) |
| mojo | main | 8 | 2.71 (2.47–3.35) | 7.07 (5.79–8.26) |
| rust | main | 8 | 1 (1–1) | 2.51 (2.14–3.03) |

### va timing6647 1 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.61 (1.52–1.78) | 16.4 (14.8–18.8) |
| dotnet | extra-dynpgo-off | 8 | 2.4 (2.27–2.58) | 24.5 (20.7–30.9) |
| dotnet | main | 8 | 1.65 (1.55–1.7) | 16.5 (14.4–21.0) |
| incumbent | main | 8 | 2.35 (2.23–2.4) | 24.3 (19.4–28.5) |
| julia | main | 8 | 1.57 (1.49–1.74) | 15.8 (13.6–21.5) |
| mojo | main | 8 | 2.66 (2.56–2.82) | 27.7 (23.2–32.9) |
| rust | main | 8 | 1 (1–1) | 10.3 (8.7–12.4) |

### va timing6647 1 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.89 (2.87–2.94) | 40.3 (40.1–40.4) |
| dotnet | extra-dynpgo-off | 8 | 5.22 (5.18–5.31) | 72.8 (72.6–72.9) |
| dotnet | main | 8 | 4.66 (4.64–4.76) | 65.0 (64.8–65.3) |
| incumbent | main | 8 | 9.44 (9.37–9.62) | 132 (131–132) |
| julia | main | 8 | 20.0 (19.8–20.3) | 278 (277–280) |
| mojo | main | 8 | 3.85 (3.83–3.93) | 53.7 (53.6–54.1) |
| rust | main | 8 | 1 (1–1) | 13.9 (13.7–14.0) |

### va timing6647 1 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.56 (1.51–1.76) | 3.97 (3.63–4.56) |
| dotnet | extra-dynpgo-off | 8 | 2.13 (2.06–2.4) | 5.4 (4.56–6.88) |
| dotnet | main | 8 | 1.4 (1.35–1.5) | 3.53 (3–4.52) |
| incumbent | main | 8 | 1.47 (1.38–1.55) | 3.74 (2.96–4.38) |
| julia | main | 8 | 1.5 (1.45–1.75) | 3.75 (3.22–5.3) |
| mojo | main | 8 | 2.66 (2.57–2.73) | 6.8 (5.72–7.79) |
| rust | main | 8 | 1 (1–1) | 2.54 (2.15–3.02) |

### va timing6647 4 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.71 (1.39–2.04) | 1.2 (0.99–1.54) |
| dotnet | extra-dynpgo-off | 8 | 2.88 (2.56–3.42) | 2.02 (1.6–2.45) |
| dotnet | main | 8 | 2.39 (1.84–2.53) | 1.65 (1.38–1.8) |
| incumbent | main | 8 | 1.41 (1.37–1.6) | 0.999 (0.825–1.25) |
| julia | main | 8 | 1.64 (1.48–1.83) | 1.16 (0.931–1.53) |
| mojo | main | 8 | 2.72 (2.51–3.15) | 2 (1.45–2.32) |
| rust | main | 8 | 1 (1–1) | 0.707 (0.578–0.895) |

### va timing6647 4 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.63 (1.32–1.86) | 4.62 (3.8–5.54) |
| dotnet | extra-dynpgo-off | 8 | 2.31 (2.11–2.7) | 6.75 (5.36–8.07) |
| dotnet | main | 8 | 1.66 (1.45–1.79) | 4.74 (3.92–5.25) |
| incumbent | main | 8 | 2.6 (2.25–2.68) | 7.44 (5.88–9.57) |
| julia | main | 8 | 1.71 (1.63–1.9) | 4.97 (4.16–6.15) |
| mojo | main | 8 | 2.66 (2.45–2.8) | 7.64 (6.14–9.36) |
| rust | main | 8 | 1 (1–1) | 2.89 (2.19–3.63) |

### va timing6647 4 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 4.27 (3.22–4.99) | 88.5 (67.0–103) |
| dotnet | extra-dynpgo-off | 8 | 4.14 (4.03–4.33) | 86.6 (82.9–89.8) |
| dotnet | main | 8 | 3.71 (3.61–3.85) | 77.0 (75.7–79.7) |
| incumbent | main | 8 | 22.7 (22.4–22.9) | 471 (471–472) |
| julia | main | 8 | 14.0 (13.9–14.1) | 291 (291–291) |
| mojo | main | 8 | 16.1 (15.9–16.3) | 335 (334–335) |
| rust | main | 8 | 1 (1–1) | 20.8 (20.6–21.0) |

### va timing6647 4 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.56 (1.32–1.95) | 1.09 (0.921–1.38) |
| dotnet | extra-dynpgo-off | 8 | 2.07 (1.86–2.42) | 1.51 (1.17–1.72) |
| dotnet | main | 8 | 1.36 (1.29–1.47) | 0.959 (0.78–1.15) |
| incumbent | main | 8 | 1.49 (1.26–1.58) | 1.03 (0.784–1.38) |
| julia | main | 8 | 1.57 (1.35–1.8) | 1.11 (0.918–1.38) |
| mojo | main | 8 | 2.61 (2.21–2.75) | 1.82 (1.46–2.14) |
| rust | main | 8 | 1 (1–1) | 0.704 (0.53–0.877) |

### dv01 shipped 1 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.4 (1.14–2.12) | 0.14 (0.108–0.179) |
| dotnet | extra-dynpgo-off | 8 | 5.13 (4.53–6.46) | 0.518 (0.376–0.624) |
| dotnet | main | 8 | 5.15 (4.72–5.58) | 0.501 (0.411–0.619) |
| incumbent | main | 8 | 1.67 (1.37–2.1) | 0.166 (0.141–0.189) |
| julia | main | 8 | 2.19 (1.71–3.48) | 0.21 (0.163–0.352) |
| mojo | main | 8 | 2.82 (2.69–4.09) | 0.274 (0.223–0.486) |
| rust | main | 8 | 1 (1–1) | 0.0972 (0.083–0.122) |

### dv01 shipped 1 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.29 (1.22–1.39) | 0.523 (0.415–0.585) |
| dotnet | extra-dynpgo-off | 8 | 4.92 (4.44–5.47) | 1.95 (1.46–2.3) |
| dotnet | main | 8 | 4.94 (4.68–5.37) | 1.96 (1.54–2.36) |
| incumbent | main | 8 | 3.86 (3.17–4.8) | 1.5 (1.22–2.09) |
| julia | main | 8 | 2.79 (2.56–3.58) | 1.13 (0.891–1.5) |
| mojo | main | 8 | 2.81 (2.33–3.58) | 1.04 (0.81–1.68) |
| rust | main | 8 | 1 (1–1) | 0.388 (0.328–0.471) |

### dv01 shipped 1 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.37 (2.35–3.04) | 57.6 (57.1–72.9) |
| dotnet | extra-dynpgo-off | 8 | 5.34 (5.28–5.5) | 129 (129–134) |
| dotnet | main | 8 | 5.36 (5.33–5.43) | 130 (130–130) |
| incumbent | main | 8 | 17.0 (16.9–17.2) | 413 (413–413) |
| julia | main | 8 | 12.5 (12.4–12.8) | 305 (304–307) |
| mojo | main | 8 | 3.01 (3–3.06) | 73.4 (73.0–73.4) |
| rust | main | 8 | 1 (1–1) | 24.3 (24.0–24.5) |

### dv01 shipped 1 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.25 (1.15–1.3) | 0.121 (0.0949–0.136) |
| dotnet | extra-dynpgo-off | 8 | 4.64 (4.33–5.11) | 0.441 (0.344–0.521) |
| dotnet | main | 8 | 4.65 (4.4–5.35) | 0.428 (0.359–0.544) |
| incumbent | main | 8 | 1.76 (1.45–2.27) | 0.166 (0.124–0.253) |
| julia | main | 8 | 1.85 (1.68–2.31) | 0.174 (0.141–0.233) |
| mojo | main | 8 | 2.59 (2.32–3.69) | 0.24 (0.19–0.389) |
| rust | main | 8 | 1 (1–1) | 0.0951 (0.0778–0.113) |

### dv01 twins1050 1 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.41 (1.08–1.65) | 8.63 (6.92–10.5) |
| dotnet | extra-dynpgo-off | 8 | 2.83 (2.28–3.25) | 17.5 (13.5–22.5) |
| dotnet | main | 8 | 2 (1.57–2.35) | 12.2 (9.57–15.6) |
| incumbent | main | 8 | 1 (1–1) | 6.12 (4.83–7.85) |
| julia | main | 8 | 1.97 (1.72–2.1) | 11.7 (9.47–14.6) |
| mojo | main | 8 | 3.24 (2.54–4.61) | 19.4 (15.3–32.5) |
| rust | main | 8 | 1.17 (1.09–1.18) | 7.04 (5.69–8.6) |

### dv01 twins1050 1 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.37 (1.11–1.56) | 34.6 (27.4–40.9) |
| dotnet | extra-dynpgo-off | 8 | 2.57 (2.11–2.89) | 67.6 (48.7–85.9) |
| dotnet | main | 8 | 1.68 (1.43–2.11) | 42.4 (33.6–54.7) |
| incumbent | main | 8 | 1 (1–1) | 25.5 (19.8–30.4) |
| julia | main | 8 | 1.94 (1.82–2.02) | 48.6 (38.8–58.9) |
| mojo | main | 8 | 3.11 (2.69–4.72) | 77.3 (61.9–142) |
| rust | main | 8 | 1.12 (1.01–1.2) | 28.5 (22.6–33.7) |

### dv01 twins1050 1 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.44 (2.43–2.46) | 89.5 (89.5–89.7) |
| dotnet | extra-dynpgo-off | 8 | 5.2 (5.17–8.13) | 190 (190–297) |
| dotnet | main | 8 | 5.26 (5.23–8.18) | 193 (192–299) |
| incumbent | main | 8 | 17.2 (17.1–17.3) | 630 (630–631) |
| julia | main | 8 | 9.31 (8.87–9.74) | 341 (325–355) |
| mojo | main | 8 | 2.86 (2.84–2.89) | 105 (105–105) |
| rust | main | 8 | 1 (1–1) | 36.6 (36.5–36.8) |

### dv01 twins1050 1 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.44 (1.26–1.59) | 8.48 (6.73–10.1) |
| dotnet | extra-dynpgo-off | 8 | 2.58 (2.31–2.92) | 16.3 (11.2–21.0) |
| dotnet | main | 8 | 1.7 (1.55–2.02) | 9.78 (7.68–12.7) |
| incumbent | main | 8 | 1 (1–1) | 5.99 (4.64–7.21) |
| julia | main | 8 | 1.98 (1.84–2.14) | 11.4 (9.6–14.1) |
| mojo | main | 8 | 3.32 (2.99–4.66) | 19.1 (15.3–33.6) |
| rust | main | 8 | 1.18 (1.07–1.23) | 6.81 (5.62–8.37) |

### dv01 twins1050 4 worker(s) — first_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.31 (1.07–1.49) | 2.28 (1.85–3.45) |
| dotnet | extra-dynpgo-off | 8 | 4.43 (2.79–5.21) | 8.03 (5.8–8.92) |
| dotnet | main | 8 | 3.64 (1.88–4.53) | 5.87 (5.18–7.9) |
| incumbent | main | 8 | 1 (1–1) | 1.78 (1.34–3.05) |
| julia | main | 8 | 2.01 (1.89–2.3) | 3.47 (2.71–6.44) |
| mojo | main | 8 | 3.18 (2.2–4.26) | 5.36 (4.36–9.67) |
| rust | main | 8 | 1.1 (1.04–1.31) | 1.91 (1.51–4) |

### dv01 twins1050 4 worker(s) — process_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.14 (1–1.24) | 8.76 (7.19–13.0) |
| dotnet | extra-dynpgo-off | 8 | 2.52 (2.14–2.95) | 20.7 (14.8–27.7) |
| dotnet | main | 8 | 1.91 (1.34–2.3) | 14.2 (12.0–17.6) |
| incumbent | main | 8 | 1.01 (1–1.16) | 7.98 (6.16–14.2) |
| julia | main | 8 | 1.94 (1.77–2.16) | 14.7 (11.2–28.0) |
| mojo | main | 8 | 2.89 (2.26–3.72) | 21.5 (17.7–36.7) |
| rust | main | 8 | 1.02 (1–1.1) | 7.74 (6.16–14.3) |

### dv01 twins1050 4 worker(s) — tree_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.41 (2.23–2.59) | 219 (204–235) |
| dotnet | extra-dynpgo-off | 8 | 2.7 (2.19–3.82) | 245 (199–347) |
| dotnet | main | 8 | 2.87 (2.61–3.31) | 261 (237–301) |
| incumbent | main | 8 | 18.7 (18.6–18.8) | 1702 (1691–1706) |
| julia | main | 8 | 4.75 (4.64–4.85) | 432 (422–441) |
| mojo | main | 8 | 3.81 (3.78–3.82) | 346 (345–347) |
| rust | main | 8 | 1 (1–1) | 90.9 (90.8–91.2) |

### dv01 twins1050 4 worker(s) — warm_run_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.35 (1–1.39) | 2.13 (1.77–2.83) |
| dotnet | extra-dynpgo-off | 8 | 2.4 (1.91–2.8) | 4.06 (2.9–5.98) |
| dotnet | main | 8 | 1.58 (1.26–1.95) | 2.58 (2.06–3.58) |
| incumbent | main | 8 | 1 (1–1.06) | 1.6 (1.31–2.95) |
| julia | main | 8 | 2.03 (1.82–2.4) | 3.29 (2.65–6.81) |
| mojo | main | 8 | 3.34 (2.4–4.27) | 5.17 (4.29–8.84) |
| rust | main | 8 | 1.16 (1.03–1.34) | 1.92 (1.51–2.91) |

### myga   — clean_build_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.82 (1.79–1.85) | 730 (714–739) |
| dotnet | main | 8 | 1.25 (1.24–1.3) | 500 (495–515) |
| incumbent | main | 8 | 2.12 (2.11–2.14) | 849 (847–851) |
| julia | main | 8 | 2.44 (2.43–2.48) | 976 (970–983) |
| mojo | main | 8 | 1.29 (1.26–1.35) | 516 (507–540) |
| rust | main | 8 | 1 (1–1) | 400 (396–401) |

### myga   — clean_build_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.81 (2.72–3.12) | 28.7 (25.7–36.5) |
| dotnet | main | 8 | 1 (1–1) | 10.2 (8.65–12.6) |
| incumbent | main | 8 | 9.94 (8.56–10.1) | 96.7 (85.7–120) |
| julia | main | 8 | 1.66 (1.54–1.84) | 16.3 (15.0–21.9) |
| mojo | main | 8 | 2.31 (2.11–2.47) | 23.7 (21.1–27.3) |
| rust | main | 8 | 1.23 (1.08–1.28) | 12.8 (10.7–14.6) |

### myga   — edit_to_verified_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.34 (2.17–2.45) | 16.5 (14.3–20.2) |
| dotnet | main | 8 | 1 (1–1) | 7.15 (6.11–9.12) |
| incumbent | main | 8 | 13.9 (13.0–15.2) | 100 (85.4–119) |
| julia | main | 8 | 1.34 (1.25–1.41) | 9.64 (8.33–11.9) |
| mojo | main | 8 | 3.31 (3.1–3.5) | 23.7 (19.9–28.5) |
| rust | main | 8 | 1.78 (1.68–1.86) | 13.0 (10.9–15.4) |

### myga   — prep_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1 (1–1.01) | 0.0521 (0.0517–0.0528) |
| dotnet | main | 8 | 2.01 (1.99–2.02) | 0.104 (0.104–0.105) |
| julia | main | 8 | 102 (88.9–117) | 5.33 (4.6–6.07) |
| mojo | main | 8 | 1 (1–1.05) | 0.0521 (0.0516–0.0546) |
| rust | main | 8 | 1.01 (1–1.02) | 0.0523 (0.052–0.0528) |

### myga   — rebuild_after_touch_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 3.59 (3.27–3.86) | 16.4 (14.2–20.0) |
| dotnet | main | 8 | 1.46 (1.35–1.59) | 6.79 (5.81–8.71) |
| incumbent | main | 8 | 21.5 (20.5–22.0) | 99.7 (84.9–119) |
| julia | main | 8 | 1 (1–1) | 4.74 (4.06–5.52) |
| mojo | main | 8 | 4.98 (4.8–5.51) | 23.6 (19.8–28.4) |
| rust | main | 8 | 2.73 (2.5–2.89) | 12.9 (10.9–15.2) |

### unseen   — clean_build_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1.85 (1.8–1.87) | 734 (725–739) |
| dotnet | main | 8 | 1.28 (1.26–1.3) | 508 (501–515) |
| incumbent | main | 8 | 2.11 (2.08–2.14) | 839 (837–844) |
| julia | main | 8 | 2.42 (2.4–2.44) | 962 (954–967) |
| mojo | main | 8 | 1.3 (1.27–1.34) | 517 (504–531) |
| rust | main | 8 | 1 (1–1) | 397 (395–403) |

### unseen   — clean_build_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.86 (2.69–3.03) | 29.0 (25.7–35.7) |
| dotnet | main | 8 | 1 (1–1) | 10.0 (8.95–12.2) |
| incumbent | main | 8 | 8.89 (7.73–9.57) | 87.3 (77.2–110) |
| julia | main | 8 | 1.69 (1.54–1.82) | 17.0 (14.5–19.9) |
| mojo | main | 8 | 2.31 (2.16–2.76) | 23.5 (20.9–28.4) |
| rust | main | 8 | 1.22 (1.1–1.45) | 12.9 (10.7–14.7) |

### unseen   — edit_to_verified_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.35 (2.04–2.54) | 16.4 (14.3–20.1) |
| dotnet | main | 8 | 1 (1–1) | 7.26 (5.65–8.17) |
| incumbent | main | 8 | 13.4 (11.6–14.0) | 93.8 (76.7–113) |
| julia | main | 8 | 1.39 (1.21–1.47) | 9.76 (8.29–11.1) |
| mojo | main | 8 | 3.39 (3.04–3.67) | 23.4 (20.1–29.7) |
| rust | main | 8 | 1.83 (1.54–1.92) | 12.6 (10.7–15.0) |

### unseen   — prep_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1 (1–1.01) | 0.0519 (0.0517–0.0527) |
| dotnet | main | 8 | 2 (1.99–2.02) | 0.104 (0.103–0.106) |
| julia | main | 8 | 98.6 (87.9–111) | 5.11 (4.56–5.81) |
| mojo | main | 8 | 1 (1–1.01) | 0.0522 (0.0518–0.0526) |
| rust | main | 8 | 1 (1–1.02) | 0.0522 (0.0517–0.0535) |

### unseen   — rebuild_after_touch_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 3.44 (3.31–3.75) | 16.3 (14.2–20.0) |
| dotnet | main | 8 | 1.45 (1.32–1.66) | 7.05 (5.49–7.97) |
| incumbent | main | 8 | 19.5 (18.3–21.2) | 93.3 (76.3–113) |
| julia | main | 8 | 1 (1–1) | 4.69 (4.17–5.32) |
| mojo | main | 8 | 5.14 (4.53–5.57) | 23.3 (20.0–29.6) |
| rust | main | 8 | 2.69 (2.49–2.82) | 12.5 (10.7–14.9) |

### va   — clean_build_peak_rss_mb

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.05 (2.03–2.08) | 821 (813–821) |
| dotnet | main | 8 | 1.27 (1.26–1.29) | 507 (504–515) |
| incumbent | main | 8 | 2.71 (2.68–2.73) | 1079 (1078–1084) |
| julia | main | 8 | 2.69 (2.59–2.71) | 1067 (1037–1090) |
| mojo | main | 8 | 1.9 (1.84–1.94) | 754 (740–778) |
| rust | main | 8 | 1 (1–1) | 400 (395–402) |

### va   — clean_build_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 3.06 (2.82–3.32) | 32.7 (28.9–39.3) |
| dotnet | main | 8 | 1 (1–1) | 10.5 (8.95–14.0) |
| incumbent | main | 8 | 15.8 (14.0–16.8) | 164 (150–195) |
| julia | main | 8 | 2.03 (1.8–2.32) | 21.7 (18.5–25.1) |
| mojo | main | 8 | 3.57 (3.21–3.9) | 38.1 (34.8–44.8) |
| rust | main | 8 | 1.6 (1.43–1.69) | 17.1 (15.0–20.0) |

### va   — edit_to_verified_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.44 (2.27–2.75) | 19.7 (17.2–22.4) |
| dotnet | main | 8 | 1 (1–1) | 8.17 (6.25–9.49) |
| incumbent | main | 8 | 21.5 (18.6–22.9) | 172 (140–217) |
| julia | main | 8 | 1.5 (1.38–2) | 12.8 (11.2–14.1) |
| mojo | main | 8 | 4.83 (4.25–5.22) | 39.3 (32.0–46.2) |
| rust | main | 8 | 2.17 (1.9–2.36) | 17.6 (14.8–21.8) |

### va   — prep_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 1 (1–1.02) | 0.052 (0.0518–0.053) |
| dotnet | main | 8 | 2 (1.99–2.06) | 0.104 (0.103–0.108) |
| julia | main | 8 | 120 (106–135) | 6.24 (5.49–7.04) |
| mojo | main | 8 | 1.01 (1–1.02) | 0.0524 (0.0517–0.0526) |
| rust | main | 8 | 1 (1–1.01) | 0.0519 (0.0518–0.0529) |

### va   — rebuild_after_touch_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 3.2 (2.94–3.55) | 19.5 (17.0–22.2) |
| dotnet | main | 8 | 1.26 (1.11–1.39) | 7.76 (5.89–9.02) |
| incumbent | main | 8 | 27.7 (25.7–30.5) | 172 (140–217) |
| julia | main | 8 | 1 (1–1) | 6.18 (5.29–7.16) |
| mojo | main | 8 | 6.25 (5.84–6.62) | 39.1 (31.8–46.0) |
| rust | main | 8 | 2.79 (2.49–3.14) | 17.4 (14.6–21.6) |

### all   — setup_wall_s

| platform | entry | machines | ratio to fastest | absolute |
|---|---|---|---|---|
| codon | main | 8 | 2.06 (1.92–2.15) | 138 (123–176) |
| dotnet | main | 8 | 1.55 (1.52–1.7) | 112 (90.6–132) |
| incumbent | main | 8 | 13.0 (12.3–13.7) | 886 (768–1078) |
| julia | main | 8 | 4.14 (3.81–4.48) | 284 (251–339) |
| mojo | main | 8 | 2.7 (2.55–3.04) | 188 (161–224) |
| rust | main | 8 | 1 (1–1) | 68.7 (59.1–85.5) |
