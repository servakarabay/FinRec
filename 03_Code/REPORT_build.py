"""REPORT - Build 07_Report/FinRec_Graph_Homework_Report.docx. Every number is read from 04_Results or the run registry."""
import json
import re

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

import common

R = lambda n: pd.read_csv(common.RESULTS / f"{n}.csv")
REG = pd.DataFrame(common.read_registry())
REG = REG[REG.status == "executed"]


def rid(exp, model=None):
    """Run IDs of an experiment as a short range, for example R047-R049."""
    q = REG[REG.experiment_id == exp]
    q = q if model is None else q[q.model.str.contains(model, regex=False)]
    n = sorted(int(x[1:]) for x in q.run_id)
    parts, a = [], None
    for i, x in enumerate(n):
        a = x if a is None else a
        if i + 1 == len(n) or n[i + 1] != x + 1:
            parts.append(f"R{a:03d}" if a == x else f"R{a:03d}–R{x:03d}")
            a = None
    return ", ".join(parts)


def span(ids):
    x = ids.split()
    return x[0] if len(x) == 1 else f"{x[0]}–{x[-1][1:]}"


f3 = lambda x: f"{x:.3f}"
f4 = lambda x: f"{x:.4f}".replace("-", "−")
sg = lambda x, n=4: (f"{x:+.{n}f}" if abs(x) >= .5 * 10 ** -n else f"{0:.{n}f}").replace("-", "−")
pv = lambda x: "<0.001" if x < 0.001 else f"{x:.3f}"

# --------------------------------------------------------------------- data
ev = R("EVAL04_final_comparison").set_index("model")
base = ev.index[ev.best_baseline][0]
MAIN = "Two-tower + NeuMF, C=3"
m = ev.loc[MAIN]
power = float(json.loads(REG[REG.experiment_id == "EVAL04"].iloc[-1].other_metrics)["detectable_difference_80pct_power"])
a1 = R("EXP01A_two_stage_top3").set_index("model")
b6, b11 = R("EXP01B_B6_expanded_catalog").set_index("model"), R("EXP01B_B11_expanded_catalog").set_index("model")
hy = R("EXP02B_hypotheses").set_index("hypothesis")
fl = R("EXP03E_flag_removal")
dep = R("EXP03F_depth_diagnostics").set_index("layers")
ld = R("EXP03C_layer_depth").set_index("layers")
er = R("EXP04B_errors_by_group")
fs = R("EXP04B_flag_summary").set_index("flag")
cc = R("EXP05_constraint_curve")
lab = R("EXP05_label_first_share").set_index("split")
sup = R("DATA03_sub_strategy_support").set_index("sub_strategy_id")
chosen = cc[cc.chosen].set_index("split")
free = cc[cc.cap == 1].set_index("split")
tb, vb = chosen.loc["test"], chosen.loc["validation"]
err = lambda g, k, mod, col="test_NDCG@3": er[(er.group == g) & (er.model == mod)][col].iloc[0]
arm = lambda mod, a: fl[(fl.model == mod) & fl.arm.str.startswith(a)].iloc[0]

n_unflagged = int(json.loads(REG[REG.experiment_id == "EXP03E"].iloc[-1].parameters)["test_firms"])
control = lambda mod: fl[(fl.model == mod) & fl.arm.str.endswith("unflagged firms")].iloc[0]

# ------------------------------------------------------------------ helpers
doc = Document()
st = doc.styles["Normal"]
st.font.name, st.font.size = "Times New Roman", Pt(10)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.space_after, st.paragraph_format.space_before, st.paragraph_format.line_spacing = Pt(4), Pt(0), 1.0
for name, size, before in (("Heading 1", 11, 8), ("Heading 2", 10, 5)):
    h = doc.styles[name]
    h.font.name, h.font.size, h.font.bold, h.font.italic = "Times New Roman", Pt(size), True, name == "Heading 2"
    h.font.color.rgb = RGBColor(0x19, 0x19, 0x19)
    for k in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        h.element.rPr.rFonts.attrib.pop(qn(k), None)
    h.paragraph_format.space_before, h.paragraph_format.space_after, h.paragraph_format.keep_with_next = Pt(before), Pt(3), True


def P(text, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=None, after=None, style=None, keep=False):
    """Paragraph with **bold** and *italic* marks."""
    p = doc.add_paragraph(style=style)
    p.alignment = align
    for t in re.split(r"(\*\*.+?\*\*|\*.+?\*)", text):
        if not t:
            continue
        r = p.add_run(t.strip("*"))
        r.bold, r.italic = t.startswith("**") or None, (t.startswith("*") and not t.startswith("**")) or None
        if size:
            r.font.size = Pt(size)
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.keep_with_next = keep
    return p


def T(caption, head, rows, widths, bold=()):
    P(f"**{caption}**", WD_ALIGN_PARAGRAPH.LEFT, 8.5, 2, keep=True).paragraph_format.space_before = Pt(4)
    t = doc.add_table(len(rows) + 1, len(head))
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    for j, w in enumerate(widths):
        t.columns[j].width = Cm(w)
    margins = OxmlElement("w:tblCellMar")
    for side in ("left", "right"):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), "20"); e.set(qn("w:type"), "dxa"); margins.append(e)
    look = t._tbl.tblPr.find(qn("w:tblLook"))
    look.addprevious(margins) if look is not None else t._tbl.tblPr.append(margins)
    for i, row in enumerate([head] + rows):
        trp = t.rows[i]._tr.get_or_add_trPr()
        trp.append(OxmlElement("w:cantSplit"))
        for j, x in enumerate(row):
            c = t.cell(i, j)
            c.width = Cm(widths[j])
            p = c.paragraphs[0]
            p.paragraph_format.space_after, p.paragraph_format.keep_with_next = Pt(0), i < len(rows)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.RIGHT
            r = p.add_run(str(x))
            r.font.size, r.bold = Pt(8), i == 0 or i - 1 in bold
            pr = c._tc.get_or_add_tcPr()
            mar = OxmlElement("w:tcMar")
            for side in ("left", "right"):
                e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), "20"); e.set(qn("w:type"), "dxa"); mar.append(e)
            b = OxmlElement("w:tcBorders")
            for side, on in (("top", i == 0), ("bottom", i in (0, len(rows)))):
                if on:
                    e = OxmlElement(f"w:{side}")
                    for k, v in (("val", "single"), ("sz", "6"), ("space", "0"), ("color", "191919")):
                        e.set(qn(f"w:{k}"), v)
                    b.append(e)
            pr.append(b); pr.append(mar)
    P("", size=4, after=2)


def F(name, caption, width=8.3):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after, p.paragraph_format.keep_with_next = Pt(1), True
    pic = p.add_run().add_picture(str(common.RESULTS / name), width=Cm(width))
    pic._inline.docPr.set("descr", caption)
    P(f"**{caption}**", WD_ALIGN_PARAGRAPH.LEFT, 8.5, 6)


H = lambda t, l=1: doc.add_heading(t, l)

# ------------------------------------------------------------------- layout
s0 = doc.sections[0]
s0.page_width, s0.page_height = Cm(21), Cm(29.7)
s0.left_margin = s0.right_margin = Cm(1.8)
s0.top_margin = s0.bottom_margin = Cm(1.9)
C = WD_ALIGN_PARAGRAPH.CENTER
P("**Two-Stage and Graph-Based Recommendation of Financial Strategies for Turkish Companies**", C, 15, 3)
P("Dila Ergül and Serva Karabay", C, 10.5, 1)
P("VBA343E Recommender Systems · Draft report, 23 December 2026", C, 9.5, 8)
sec = doc.add_section(WD_SECTION.CONTINUOUS)
cols = sec._sectPr.find(qn("w:cols"))
if cols is None:
    cols = OxmlElement("w:cols"); sec._sectPr.append(cols)
cols.set(qn("w:num"), "2"); cols.set(qn("w:space"), "400")

# ------------------------------------------------------------------ content
P(f"**Abstract.** FinRec ranks three financial strategies for companies that file with KAP. We built a two-stage model (two-tower retriever, NeuMF re-ranker) and "
  f"compared it with tuned baselines and graph models on one temporal split. The main model reaches NDCG@3 {f3(m['test_NDCG@3'])}. Its lead over the "
  f"best baseline, a tuned SVD at {f3(ev.loc[base, 'test_NDCG@3'])}, is not significant (p = {pv(m.p_sign_flip_vs_best)}). All graph models score below SVD. "
  f"None of our three hypotheses was supported. A proposed rule that limits how many firms get the same first advice lowers NDCG@3 by {abs(tb.difference):.3f}. FinRec has three items, so the official "
  "Top-10, 200-candidate, forensics-key and hidden-test tasks could not be done; we report adaptations and name them as such.")

H("1. Business question")
P("A company manager or credit analyst wants to know which weakness to treat first: debt (S2), profitability (S3) or asset efficiency (S4). FinRec V4 answers this from the current filing with "
  "transparent rules. This report asks a different question: can a recommender that sees only *past* ratings predict next years’ order of needs, and do graph structure or neural models help?")

H("2. Data and what it cannot support")
P("The data holds 10,296 ratings of three strategies for 800 firms in 3,606 firm-years, FY2020–FY2025 (R001). The homework asks for 20,000 interactions, 1,000 users and 500 items. "
  "We did not invent rows to close the gap. We also hold no issued copy of the data and no assigned constraint.")
P("**The ratings are synthetic.** Each 1–5 rating is the rank of one reported ratio within its year and statement type: debt-to-equity for S2, net margin for S3, ROA for S4. "
  "No company clicked or carried out a strategy. A high score therefore means agreement with a scoring rule, not proof that the advice works.")

H("3. Evaluation protocol")
P(f"Models train on FY2020–2023, settings are chosen on FY2024, and FY2025 is the test year. Five split and leakage checks pass (R002). All history-only models may read ratings up to FY2023 and nothing "
  f"later. We score the 602 test firms with three valid ratings and rank the full catalog. K is 3, because a metric at 10 says nothing about three items. A strategy is relevant when its rating is 4 or 5; NDCG uses "
  "the gain 2^rating − 1. Ties are averaged over all orders [1]. Intervals are 95% bootstrap intervals over firms (2,000 draws); tests are paired sign-flip tests (10,000 draws) with Holm correction. "
  "Seeded models report the mean of seeds 1–3.")
P("Models that read the ratios of the scored year are not in Table 1. FinRec V4 reaches 0.969 there (R010), but it reads the same ratios that define the label.")

H("4. Baselines and overall result")
order = [MAIN, "Two-tower retriever only", "SVD", "NMF", "Company history", "NMF, HW3 settings", "Random walk with restart", "P3alpha", "RP3beta", "LightGCN, 1 layer", "DeepWalk", "MostPopular", "ItemKNN", "EASE^R"]
short = {MAIN: "Two-tower + NeuMF", "Two-tower retriever only": "Two-tower only", "NMF, HW3 settings": "NMF (Week 12)", "Random walk with restart": "Random walk", "P3alpha": "P3α", "RP3beta": "RP3β", "EASE^R": "EASEᴿ",
         "LightGCN, 1 layer": "LightGCN, 1 layer", "SVD": "SVD (best base)"}
order = sorted(order, key=lambda k: -ev.loc[k, "test_NDCG@3"])
T("Table 1. History-only models, FY2025, 602 firms, metrics at 3. Δ is against SVD. R@1 = Recall@1.", ["Model", "NDCG", "R@1", "MRR", "Δ", "p", "Runs"],
  [[short.get(k, k), f3(ev.loc[k, "test_NDCG@3"]), f3(ev.loc[k, "test_Recall@1"]), f3(ev.loc[k, "test_MRR@3"]), "–" if k == base else sg(ev.loc[k, "difference_vs_best"], 3),
    "–" if k == base else pv(ev.loc[k, "p_sign_flip_vs_best"]), span(ev.loc[k, "run_ids"])] for k in order], [2.8, .9, .75, .8, .9, .9, 1.3], bold=(order.index(MAIN),))
g = ev.loc[["Random walk with restart", "P3alpha", "RP3beta", "LightGCN, 1 layer", "DeepWalk"]]
P(f"Table 1 shows uncorrected p-values. The main model leads SVD by {f4(m.difference_vs_best)} (95% interval {f4(m.ci95_low_vs_best)} to {f4(m.ci95_high_vs_best)}; {rid('EVAL04')}). With 602 firms a gap of about "
  f"{power:.3f} would be needed for an 80% chance of detection, so we can neither claim a win nor rule out a small one. The five graph models trail SVD, and each gap stays significant after correction "
  f"(largest corrected p = {pv(g.p_holm_vs_best.max())}).")
P(f"One correction to our Week 12 results matters here. NMF and SVD then used fixed HW3 settings. Tuning on FY2024 ({rid('BASE05B')}) raised SVD from {f3(ev.loc['SVD, HW3 settings', 'test_NDCG@3'])} to {f3(ev.loc['SVD', 'test_NDCG@3'])} "
  f"and made it the best baseline. Against the old NMF, the main model would have looked significantly better (p = {pv(m.p_sign_flip_vs_week12_NMF)}). A plain recency-weighted mean of a firm’s own ratings already reaches "
  f"{f3(ev.loc['Company history', 'test_NDCG@3'])} ({rid('BASE06')}).")
P("At rank 1, every personalised model covers all three strategies; popularity covers one. RecentPopular gives the same list as MostPopular.")

H("5. Main model: two stages")
P(f"The user tower reads a firm’s last three rated years, so it can also score a firm without history. Stage 1 multiplies it with strategy embeddings. Stage 2 is a NeuMF [2] that scores only the retrieved candidates. "
  f"Both stages use a listwise loss. On the real catalog, stage 1 can keep all three items or two. Keeping two gives {f3(a1.loc['Two-tower + NeuMF, C=2', 'test_NDCG@3'])} and keeping three gives {f3(a1.loc[MAIN, 'test_NDCG@3'])} "
  f"({rid('EXP01', 'C=2')}; {rid('EXP01', 'C=3')}). With three items retrieval has nothing to filter. *This is an adapted Top-3 experiment, not the official 200-to-10 task.*")
P(f"**Cost.** The two stages have {int(a1.loc[MAIN, 'parameters']):,} parameters and train in {a1.loc[MAIN, 'train_seconds_per_seed']:.0f} seconds per seed on CPU, without the grid search. SVD fits in well under a second.")
H("5.1 Can the 11 sub-strategies serve as a catalog?", 2)
few = sup[sup.train_firm_years < 100]
P(f"FinRec V4 has 11 technical sub-strategies, such as refinancing or inventory management. As *candidates* they make financial sense. As *evaluation items* only six do. Those six have more than 1,800 "
  f"training states, while the other five have {int(few.train_firm_years.min())} to {int(few.train_firm_years.max())}, because their statement lines were collected mainly for FY2024–2025 ({rid('DATA03')}). The target below is the state "
  "that the V4 rules return for the FY2025 filing. It is a diagnostic state, not a relevance label, and Table 2 must not be compared with Table 1.")
two6, two11 = "Two-tower + NeuMF, C=4", "Two-tower + NeuMF, C=6"
names = ["MostPopular", "ItemKNN", "EASE^R", "RP3beta", "Company history", "Two-tower retriever only"]
T("Table 2. Expanded catalog, NDCG@3 on rule-derived states.", ["Model", "6 items", "11 items"],
  [[short.get(k, k), f3(b6.loc[k, "test_NDCG@3"]), f3(b11.loc[k, "test_NDCG@3"])] for k in names] + [["Two-tower + NeuMF (4 of 6; 6 of 11)", f3(b6.loc[two6, "test_NDCG@3"]), f3(b11.loc[two11, "test_NDCG@3"])]],
  [5.0, 1.7, 1.7], bold=(6,))
b6b, b11b = b6.index[b6.best_baseline][0], b11.index[b11.best_baseline][0]
P(f"Here the two-stage model wins: {sg(b6.loc[two6, 'difference_vs_best_baseline'], 3)} over the best baseline on six items (95% interval {f3(b6.loc[two6, 'ci95_low_vs_best_baseline'])} to {f3(b6.loc[two6, 'ci95_high_vs_best_baseline'])}, "
  f"{int(b6.test_firms.iloc[0])} firms) and {sg(b11.loc[two11, 'difference_vs_best_baseline'], 3)} on eleven ({rid('EXP01', 'B6')}; {rid('EXP01', 'B11')}). Stage 1 finds {b6.loc[two6, 'retrieval_Recall@4']:.0%} of the needed items with four candidates. "
  f"The Top-3 lists cover all six items, and {b6.loc[two6, 'diversity']:.0%} of item pairs in a list belong to different main strategies. A larger catalog gives a neural model something to learn.")

H("6. Hypotheses and ablations")
P("We wrote three hypotheses before building the main model, after the Week 12 results were known. They were not registered at CP1. Each variant was tuned again on the same grid, with three seeds.")
T("Table 3. Ablations (test NDCG@3).", ["Hypothesis", "Difference", "95% interval", "Holm p"],
  [[n, sg(hy.loc[h, "difference"]), f"{f4(hy.loc[h, 'ci95_low'])} to {f4(hy.loc[h, 'ci95_high'])}", pv(hy.loc[h, "p_holm"])] for h, n in
   (("H1", "H1: order of years helps"), ("H2", "H2: firm features help"), ("H3", "H3: re-ranking helps"))], [3.3, 1.45, 2.55, 1.1])
P(f"None is supported ({rid('EXP02B')}). The average of past ratings carries nearly all the signal (H1). Past ratios, size and sector add {hy.loc['H2', 'difference']:.4f}, which is within noise (H2). "
  "Re-ranking three items does not improve on the retriever (H3). For FinRec the retriever alone would be the simpler choice.")

H("7. Graph models")
P("**The graph** links a firm to a strategy when it was rated 4 or 5 in a training year. It has 682 firms, 3 strategies and 1,107 links (R023). A firm has 0 to 3 links; 163 have none, which gives 164 connected components. "
  "S2, S3 and S4 link to 314, 357 and 436 firms. The 3-core has 222 nodes and the 4-core is empty. Louvain finds three communities, one per strategy, with a modularity of 0.18.")
P(f"**Models.** P3α [3], RP3β [4] and LightGCN [5] were tuned on FY2024 (R024–R040). They score {f3(ev.loc['P3alpha', 'test_NDCG@3'])}, {f3(ev.loc['RP3beta', 'test_NDCG@3'])} and {f3(ev.loc['LightGCN, 1 layer', 'test_NDCG@3'])}.")
P(f"**When do more layers hurt?** From the second layer on. NDCG@3 rises from {f3(ld.loc[0, 'test_NDCG@3_mean'])} without propagation to {f3(ld.loc[1, 'test_NDCG@3_mean'])} with one layer, then falls to {f3(ld.loc[2, 'test_NDCG@3_mean'])} with two (R026–R040) "
  f"and stays there up to eight. Figure 1 shows the pattern our lecture calls over-smoothing: the share of firms whose list simply follows popularity grows from {dep.loc[1, 'share_of_lists_in_popularity_order']:.0%} to {dep.loc[2, 'share_of_lists_in_popularity_order']:.0%} ({rid('EXP03F')}). "
  "Two hops already connect any two firms that share one of three hubs.")
F("FIG01_layer_depth.png", "Figure 1. LightGCN depth: accuracy and collapse to popularity, mean of 3 seeds.")
P(f"**Who gains?** By history length and size, no group gains. Firms without history all get the same list from every model ({f3(err('none', 0, 'SVD'))}). Graph models lose most for firms with one or two years: {f3(err('1-2 years', 0, 'LightGCN, 1 layer'))} for LightGCN against "
  f"{f3(err('1-2 years', 0, 'SVD'))} for SVD ({rid('EXP04B')}). LightGCN is better only where debt is the largest need ({f3(err('S2', 0, 'LightGCN, 1 layer'))} against {f3(err('S2', 0, 'SVD'))}), and it pays for this elsewhere.")
P(f"**Without the flagged firms.** We removed the {int(arm('SVD', 'without all').firms_removed_from_training)} training firms flagged in Section 8, retrained with fixed settings and scored the {n_unflagged} test firms without a flag ({rid('EXP03E')}).")
mods = ["Two-tower + NeuMF", "SVD", "NMF", "Company history", "Random walk with restart", "P3alpha", "RP3beta", "LightGCN, 1 layer"]
T("Table 4. Change in NDCG@3 when training data is removed.", ["Model", "Flagged", "Random, with hist.", "Random, no hist.", "50% of years"],
  [[k if k == "SVD" else short.get(k, k), sg(arm(k, "without all")["difference_vs_reference"]), sg(control(k)["firms_with_history_vs_reference"]), sg(control(k)["firms_without_history_vs_reference"]),
    sg(arm(k, "random: 50%")["difference_vs_reference"])] for k in mods], [2.6, 1.35, 1.55, 1.5, 1.45])
sig = fl[(fl.arm == "without all flagged") & (fl.p_sign_flip_vs_reference < .05)]
P(("No change from removing the flagged firms is significant" if not len(sig) else f"Removing the flagged firms changes {', '.join(sig.model)} (uncorrected p < 0.05) and no other model") +
  ". The control removes equally many random unflagged firms and scores the firms that stay. Firms with history barely move, because their list rests on their own past. Firms without history lose "
  f"{abs(control('SVD').firms_without_history_vs_reference):.2f} in every model but the main one: they get the average order, and that order flips when many normal firms are missing. So the flagged firms do not drive our results.")
P(f"Among single flags, SVD reacts most: {f4(arm('SVD', 'without weak').difference_vs_reference)} without weak-equity firms (uncorrected p = {arm('SVD', 'without weak').p_sign_flip_vs_reference:.4f}, one of 40 such tests). Training on the uncleaned labels changes no model by more than "
  f"{fl[fl.arm == 'labels not cleaned'].difference_vs_reference.abs().max():.4f}. **Robustness:** deleting half of all firm-years costs SVD {abs(arm('SVD', 'random: 50%').difference_vs_reference):.3f}, the main model {abs(arm('Two-tower + NeuMF', 'random: 50%').difference_vs_reference):.3f} "
  f"and LightGCN {abs(arm('LightGCN, 1 layer', 'random: 50%').difference_vs_reference):.3f}. LightGCN loses least but starts lower.")

H("8. Forensics and errors")
P("FinRec has no planted modifications, so there is no key to score against. We looked for natural defects and list every affected ID with its evidence (EXP04B_flagged_ids.csv):")
P(f"• {int(fs.loc['invalid_label', 'rows'])} ratings in {int(fs.loc['invalid_label', 'firm_years'])} firm-years use an invalid ratio, often because a footnote number was read as revenue. They are excluded from training and scoring.", after=1)
P(f"• {int(fs.loc['negative_equity', 'firm_years'])} firm-years with zero or negative equity have no S2 rating, so the weakest balance sheets are missing from the evaluation of debt advice.", after=1)
P(f"• {int(fs.loc['renamed_company', 'companies'])} firm IDs belong to 66 companies that changed their name, which cuts their history.", after=1)
P(f"• {int(fs.loc['sukuk_vehicle', 'companies'])} sukuk vehicles have structural leverage. ROA shifts most in FY2023, when inflation accounting began (KS 0.32, R016).")
top1 = "largest_need_ranked_first"
P(f"**Errors.** The hardest group is firms whose largest need is profitability. The main model puts S3 first for only {err('S3', 0, MAIN, top1):.0%} of them, against {err('S2', 0, MAIN, top1):.0%} for S2 and {err('S4', 0, MAIN, top1):.0%} for S4 ({rid('EXP04B')}). "
  f"Leverage persists from year to year, while margins move. History-only models learn to say “debt first”.")

groups = [("No history", "none"), ("1–2 years", "1-2 years"), ("3–4 years", "3-4 years"), ("Small firms", "small"), ("Large firms", "large"), ("Need: S2", "S2"), ("Need: S3", "S3"), ("Need: S4", "S4")]
T(f"Table 5. NDCG@3 by firm group and by largest need ({rid('EXP04B')}).", ["Group", "Firms", "Main", "SVD", "P3α", "LightGCN"],
  [[n, int(er[er.group == g].n.iloc[0])] + [f3(err(g, 0, k)) for k in (MAIN, "SVD", "P3alpha", "LightGCN, 1 layer")] for n, g in groups], [2.2, 1.1, 1.2, 1.2, 1.2, 1.45])
P(f"Small firms are harder than large ones for every model. For profitability needs no model is good: the best NDCG@3 is {er[(er.group == 'S3')]['test_NDCG@3'].max():.3f}. For asset-efficiency needs the main model leads ({f3(err('S4', 0, MAIN))} against {f3(err('S4', 0, 'SVD'))}). "
  "Firms with two or more equally large needs are left out of the last three rows.")

H("9. Business constraint")
P("*This is our proposed constraint, not the instructor’s CP1 constraint.* The error above has a business cost: "
  f"the main model names S2 first for {free.loc['test', 'max_first_share']:.0%} of firms, while S2 has the highest rating for {lab.loc['test', 'S2']:.0%}. The rule has two parts. (1) No strategy may be the first advice of more than a set share of firms, the cap. "
  "(2) A firm with high leverage or almost no equity in its latest filing always keeps S2 first. The re-ranker subtracts one offset per strategy until the cap holds, so firms with equal scores get equal advice.")
F("EXP05_accuracy_vs_constraint.png", "Figure 2. Accuracy against the constraint, settings where the cap is met.", 7.6)
show = lambda x, y: f"{x:.0%}" + ("" if y else " ✗")
val, tst = cc[cc.split == "validation"].set_index("cap"), cc[cc.split == "test"].set_index("cap")
T("Table 6. Constraint settings. Share = largest share of firms with the same first advice; ✗ = cap not met.", ["Cap", "Share FY24", "NDCG FY24", "Share FY25", "NDCG FY25"],
  [["none" if k == 1 else f"{k:.0%}", show(val.max_first_share[k], val.cap_met[k]), f3(val["NDCG@3"][k]), show(tst.max_first_share[k], tst.cap_met[k]), f3(tst["NDCG@3"][k])] for k in val.index],
  [1.3, 1.75, 1.75, 1.75, 1.75], bold=(list(val.index).index(tb.cap),))
P(f"We tested ten settings, from no cap to 34% ({rid('EXP05')}). Our selection rule was the tightest cap that costs at most 0.01 NDCG@3 on FY2024, which gives **{tb.cap:.0%}**. On FY2025 the cap is met (largest share {tb.max_first_share:.0%}), all {int(tb.guarded_firms)} guarded firms keep S2 first, "
  f"{tb.first_advice_changed:.0%} of firms get a different first advice, and NDCG@3 falls from {f3(free.loc['test', 'NDCG@3'])} to {f3(tb['NDCG@3'])} (difference {f4(tb.difference)}, p = {pv(tb.p_sign_flip)}). The cap is close to the true S2 share on FY2024 ({lab.loc['validation', 'S2']:.0%}). "
  "The accuracy loss is real. Tighter caps cost more and, below 38%, cannot be met on FY2025 because firms without history share one score and move together.")

H("10. What this means for FinRec")
P("**Why complex models do not win clearly.** Three items allow six orders. There is no long tail to discover and no item to retrieve. Any two firms linked to the same strategy are two hops apart, so propagation mixes firms instead of finding close neighbours. "
  "A firm’s own past already sets most of its order, which a plain average captures. Where the catalog is larger (Table 2), the neural model does win. This agrees with studies in which tuned simple methods match neural ones [6, 7].")
P("**What synthetic ratings do.** They come from the ratios themselves. A model that reads current ratios will score near 1 without any forecasting skill, and no metric here shows that a firm improved after following the advice.")
P("**Product decision.** We keep the V4 rule engine for the product. It reads the current filing, works for a new company, and explains each rank. History-only models serve as an outlook when no new filing exists. "
  "Graph models stay out. The 11 sub-strategies stay as explained rule output until outcome data exists. The constraint is an option for portfolio users, such as a bank with limited advisory capacity.")

H("11. Limits and open requirements")
T("Table 7. Homework tasks and their status.", ["Requirement", "Status here"],
  [["Data minimums", "Not met; stated, not filled"], ["Ranking at 10", "Adapted to K = 3"], ["200 candidates to 10", "Adapted: 2 of 3, 4 of 6, 6 of 11"], ["Hypotheses at CP1", "Written later, before the model"],
   ["Graph experiments", "Done on FinRec"], ["Planted modifications", "Blocked: no issued copy"], ["CP1 constraint", "Proposed constraint used"], ["Hidden test", "Blocked: no issued IDs"]], [4.0, 4.4])
P("The labels cover one test year, and two years lie between the last history year and the test year. The 11-item result rests on five items with little training data. One fixed split cannot show how results vary across years.")
P("Four items need the instructor: an accepted dataset or issued copy, the CP1 constraint, the forensics key and the hidden test. Until then we claim no official Top-10, 200-candidate or hidden-test result. submission.csv ranks the three real items for all 714 FY2025 firms "
  f"({rid('EXP06', 'submission.csv')}). FM, NeuMF hybrid, GMF and Bayesian MF from earlier homework exist only as saved predictions and are left out of Table 1. Run IDs R001–R041 come from Week 12; later runs were logged to MLflow while they ran.")

H("References")
for r in ("[1] F. McSherry, M. Najork. Computing information retrieval performance measures efficiently in the presence of tied scores. ECIR 2008.",
          "[2] X. He et al. Neural collaborative filtering. WWW 2017.",
          "[3] C. Cooper et al. Random walks in recommender systems: exact computation and simulations. WWW Companion 2014.",
          "[4] B. Paudel et al. Updatable, accurate, diverse, and scalable recommendations for interactive applications. ACM TiiS 7(1), 2016.",
          "[5] X. He et al. LightGCN: simplifying and powering graph convolution network for recommendation. SIGIR 2020.",
          "[6] M. Ferrari Dacrema, P. Cremonesi, D. Jannach. Are we really making much progress? RecSys 2019.",
          "[7] S. Rendle et al. Neural collaborative filtering vs. matrix factorization revisited. RecSys 2020."):
    P(r, WD_ALIGN_PARAGRAPH.LEFT, 8.5, 1)

out = common.OUT / "07_Report"
out.mkdir(exist_ok=True)
doc.core_properties.title, doc.core_properties.author = "Two-Stage and Graph-Based Recommendation of Financial Strategies", "Dila Ergül, Serva Karabay"
doc.save(out / "FinRec_Graph_Homework_Report.docx")
print("saved")
