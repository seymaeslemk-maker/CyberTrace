"""Generate figures from the measured CSV files, without a database connection."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

p = Path(__file__).parent
with (p / "summary.csv").open() as f:
    stats = {r["key"]: r for r in csv.DictReader(f)}
with (p / "runs.csv").open() as f:
    runs = list(csv.DictReader(f))
labels = ["Eğitim", "Test", "Sınıf dağılımı", "Kritik geçmiş", "Üçlü JOIN", "Model bilgisi"]
ink, teal, steel = "#102d49", "#007d76", "#577493"
plt.rcParams.update({"font.size": 11, "text.color": ink, "axes.labelcolor": ink,
                     "xtick.color": ink, "ytick.color": ink, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.spines.left": False})
def tr(x):
    return f"{x:.4f}".replace(".", ",")


def compare(name, title, series):
    fig, axes = plt.subplots(2, 3, figsize=(12, 5.8))
    fig.subplots_adjust(left=.12, right=.97, top=.78, bottom=.15, wspace=.66, hspace=.68)
    fig.text(.035,.92,title,size=18,weight="bold")
    fig.text(.035,.855,"Medyan çalışma süresi (ms)  •  Her ölçüm grubu 20 tekrar  •  Panellerin ölçekleri farklıdır.")
    for i, ax in enumerate(axes.flat, 1):
        numbers = [float(stats[f"{key}-Q{i}"]["exec_median"]) for key,_ in series]
        ax.barh([1,0], numbers, color=[steel,teal], height=.55)
        ax.set_yticks([1,0],[label for _,label in series],fontsize=9)
        ax.set_title(f"Q{i}   {labels[i-1]}",loc="left",weight="bold",fontsize=12)
        ax.set_xlim(0,max(numbers)*1.6)
        ax.set_ylim(-.6,1.6)
        ax.tick_params(axis="y",length=0)
        ax.tick_params(axis="x",labelsize=8)
        for y,v in zip([1,0],numbers):
            ax.text(v+max(numbers)*.04,y,tr(v),va="center",fontsize=10)
    fig.text(.035,.035,"Temel  •  5.000 ağ, 3 olay    |    Büyük  •  50.000 ağ, 30.000 olay    |    İki ölçekte de bir eğitim kaydı    •    PostgreSQL 16",fontsize=9)
    fig.savefig(p/name, dpi=180)
    plt.close(fig)


compare("indeks.png","Temel veri hacminde indekslerin etkisi",
        [("base-plain","İndekssiz"),("base-indexed","16 indeks")])
compare("hacim.png","İndeksli sorgularda veri hacminin etkisi",
        [("base-indexed","Temel"),("scale-indexed","Büyük")])
fig, ax = plt.subplots(figsize=(10,5.2))
fig.subplots_adjust(left=.18,top=.79,bottom=.18,right=.95)
fig.text(.04,.91,"Sorgu sürelerinin tekrarlar arasındaki değişimi",size=17,weight="bold")
fig.text(.04,.84,"Temel veri hacmi  •  16 indeks mevcut  •  Her nokta bir çalışma, çizgi medyan")
for i, label in enumerate(labels,1):
    key=f"base-indexed-Q{i}"
    values=[float(r["execution_ms"]) for r in runs if r["key"]==key]
    ax.scatter(values,[6-i+(j%5-2)*.055 for j in range(len(values))],c=teal,alpha=.46,s=24)
    ax.plot(float(stats[key]["exec_median"]),6-i,"|",color=ink,ms=22,mew=2.5)
ax.set_yticks(range(5,-1,-1),labels)
ax.set_xscale("log")
ax.set_xticks([.003,.01,.03,.1,.3,1],["0,003","0,01","0,03","0,1","0,3","1"])
ax.set_xlabel("Execution Time (ms, logaritmik ölçek)")
ax.grid(axis="x",alpha=.25)
fig.savefig(p/"sure.png",dpi=180)
