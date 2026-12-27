import pandas as pd
from extra import *
from docx import Document
from docx.shared import Pt, Inches
D = Document(); D.styles["Normal"].font.size = Pt(10)
for x in D.sections: x.top_margin = x.bottom_margin = x.left_margin = x.right_margin = Inches(0.7)
def bullets(items):
    for i in items: D.add_paragraph(i, style="List Bullet")
def table(df):
    t = D.add_table(rows=1, cols=len(df.columns)); t.style = "Light Grid Accent 1"
    for c, h in zip(t.rows[0].cells, df.columns): c.text = str(h)
    for row in df.itertuples(index=False):
        for c, v in zip(t.add_row().cells, row):
            c.text = f"{v:,.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)
D.add_heading("CFO memo: Zippto Night Owl", 1)
D.add_paragraph("Decision: stop blanket free delivery at night now. Keep nights on trial for 4 weeks, and test fewer night stores in Hyderabad and Gurugram.").runs[0].bold = True
D.add_heading("Evidence", 2)
bullets(["Nights lose ₹21.52 per order after store cost (about ₹6.3 lakh in 8 weeks); day orders earn ₹97.17. A store needs about 47 night orders a night to cover ₹2,300 and averages about 33.",
 "The loss is concentrated: Hyderabad -₹52.14 and Gurugram -₹50.65 per night order, against Mumbai -₹9.41 and Bengaluru -₹1.77.",
 "Free delivery's 14.85% lift in night orders faded from about 37% in the first week to about 0% in the eighth. It did not raise night conversion, AOV or day orders significantly, and lowered margin per user."])
D.add_heading("Risks", 2)
bullets(["Removing free delivery may upset users who got used to it. Track night orders weekly.",
 "Closing night stores may lose orders that other stores cannot serve. Test before closing.",
 "Only 8 weeks of data, and growth could still arrive later. Night orders have not grown so far (about 3,900 in week 1, 3,500 in week 8)."])
D.add_page_break()
D.add_heading("M1. Data quality", 1)
table(quality)
D.add_paragraph("Order rows went from 340,249 raw to 316,981 clean delivered orders.")
D.add_heading("M2. Unit economics (since launch, ₹ per order)", 1)
D.add_paragraph("Margin = 22% × (GMV - discount) + delivery fee - rider - packaging - night store cost. Night orders are not margin-positive overall. They earn ₹48.71 before store cost and lose ₹21.52 after it. Refunds are not deducted (the cost sheet definition); deducting margin on refunds lowers night margin by about ₹2.8.")
table(eco)
D.add_heading("M4. Experiment: free delivery vs control", 1)
D.add_paragraph(f"Randomisation: sample ratio p = {srm:.2f}, city mix p = {city_p:.2f}, and no significant difference in pre-launch behaviour.")
table(balance.round(4))
D.add_paragraph("Effect (difference = free minus control, 95% confidence interval, Welch t-test; p shown as 0 means below 0.0001):")
table(effect.round(4))
D.add_paragraph("Novelty check: weekly lift in night orders per user.")
table(novelty.round(1))
D.add_paragraph("Could this be wrong? Night AOV compares only users who ordered, so it is not a pure randomised comparison. Many metrics were tested. Users in both groups share stores and riders, which could affect each other.")
D.add_heading("M7. AI judgment", 1)
bullets(["AI (Claude) wrote the cleaning SQL, analysis, dashboard and a draft of this report.",
 "Checks run: all refunds matched a delivered order, duplicate rows had no conflicting GMV, the random split was balanced, and the dashboard night margin matched the query.",
 "Where AI was wrong: its first script used a DuckDB method that no longer exists and crashed. Its first report also left out the significance and novelty analysis the brief requires, and recommended actions without them.",
 "My own check: [write one thing you verified yourself]"])
D.add_heading("M3. The 12 answers with queries", 1)
A = ["316,981","Bengaluru ₹3,21,23,772; Mumbai ₹2,91,64,027; Gurugram ₹1,70,17,373; Hyderabad ₹1,68,15,853","16.89%","Night ₹475.08; day ₹575.30","Night 80.31%; day 66.58%","Night -₹21.52; day ₹97.17","Hyderabad (-₹52.14)","85.72%","Night 2.72%; day 1.81%","3,702","102,224","Free 0.7467; control 0.6501; lift 14.85%"]
for n, s in Q.items():
    D.add_heading(f"Q{n}. {A[n-1]}", 3)
    r = D.add_paragraph().add_run(s); r.font.name = "Courier New"; r.font.size = Pt(7.5)
D.add_paragraph("Views such as clean, econ and store_cost are defined in analysis.py.")
D.save("Zippto_report.docx")
