"""
analytics.py — Matplotlib charts embedded in Tkinter frames.
"""

import tkinter as tk
from tkinter import ttk
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from datetime import datetime, timedelta

from app import database as db

# ── Colour palette ─────────────────────────────────────────────────────────────
PALETTE  = ["#2E75B6", "#70AD47", "#ED7D31", "#FFC000", "#5B9BD5",
            "#A9D18E", "#FF7070", "#9DC3E6"]
BG       = "#0f172a"
PANEL    = "#1e293b"
TEXT_CLR = "#f1f5f9"
GRID_CLR = "#334155"


def _style_ax(ax, title=""):
    ax.set_facecolor(PANEL)
    ax.tick_params(colors=TEXT_CLR, labelsize=9)
    ax.xaxis.label.set_color(TEXT_CLR)
    ax.yaxis.label.set_color(TEXT_CLR)
    for spine in ax.spines.values():
        spine.set_edgecolor(GRID_CLR)
    ax.grid(color=GRID_CLR, linestyle="--", linewidth=0.5, alpha=0.7)
    if title:
        ax.set_title(title, color=TEXT_CLR, fontsize=11, fontweight="bold", pad=8)


def make_canvas(fig, parent) -> FigureCanvasTkAgg:
    canvas = FigureCanvasTkAgg(fig, master=parent)
    canvas.draw()
    canvas.get_tk_widget().configure(bg=BG, highlightthickness=0)
    canvas.get_tk_widget().pack(fill="both", expand=True)
    return canvas


# ── Chart 1: Daily Attendance Bar Chart ───────────────────────────────────────

def daily_bar_chart(parent) -> FigureCanvasTkAgg:
    data  = db.get_daily_counts(last_n_days=10)
    dates = [d[0][5:] for d in data]   # MM-DD
    counts= [d[1] for d in data]

    fig = Figure(figsize=(6, 3.2), facecolor=BG, tight_layout=True)
    ax  = fig.add_subplot(111)
    ax.set_facecolor(PANEL)

    bars = ax.bar(dates, counts, color=PALETTE[0], edgecolor="none", width=0.6)
    for bar, val in zip(bars, counts):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
                str(val), ha="center", va="bottom", color=TEXT_CLR, fontsize=9)

    _style_ax(ax, "Daily Attendance (Last 10 Days)")
    ax.set_xlabel("Date", color=TEXT_CLR)
    ax.set_ylabel("Students Present", color=TEXT_CLR)
    ax.set_ylim(0, max(counts + [1]) + 2)

    return make_canvas(fig, parent)


# ── Chart 2: Subject-wise Pie Chart ───────────────────────────────────────────

def subject_pie_chart(parent) -> FigureCanvasTkAgg:
    data   = db.get_subject_distribution()
    labels = [d[0] for d in data]
    sizes  = [d[1] for d in data]

    fig = Figure(figsize=(5, 3.5), facecolor=BG, tight_layout=True)
    ax  = fig.add_subplot(111)
    ax.set_facecolor(BG)

    if not any(sizes):
        ax.text(0.5, 0.5, "No Data Yet", ha="center", va="center",
                color=TEXT_CLR, fontsize=13, transform=ax.transAxes)
        ax.set_facecolor(PANEL)
    else:
        wedges, texts, autotexts = ax.pie(
            sizes, labels=None, autopct="%1.1f%%",
            colors=PALETTE[:len(labels)],
            startangle=140, pctdistance=0.82,
            wedgeprops={"edgecolor": BG, "linewidth": 2}
        )
        for at in autotexts:
            at.set_color("white")
            at.set_fontsize(8)
        legend = ax.legend(wedges, labels, loc="lower center",
                           bbox_to_anchor=(0.5, -0.15), ncol=2,
                           fontsize=8, framealpha=0, labelcolor=TEXT_CLR)

    ax.set_title("Attendance by Subject", color=TEXT_CLR, fontsize=11,
                 fontweight="bold", pad=8)
    return make_canvas(fig, parent)


# ── Chart 3: Top Students Horizontal Bar ──────────────────────────────────────

def top_students_chart(parent) -> FigureCanvasTkAgg:
    data   = db.get_top_students(8)
    names  = [f"{d['name']} ({d['roll_no']})" for d in data]
    counts = [d["total"] for d in data]

    fig = Figure(figsize=(6, 3.5), facecolor=BG, tight_layout=True)
    ax  = fig.add_subplot(111)
    ax.set_facecolor(PANEL)

    colors = [PALETTE[1] if i == 0 else PALETTE[0] for i in range(len(names))]
    bars   = ax.barh(names[::-1], counts[::-1], color=colors[::-1],
                     edgecolor="none", height=0.6)
    for bar, val in zip(bars, counts[::-1]):
        ax.text(bar.get_width() + 0.1, bar.get_y() + bar.get_height()/2,
                str(val), va="center", color=TEXT_CLR, fontsize=9)

    _style_ax(ax, "Top Students by Attendance")
    ax.set_xlabel("Total Sessions", color=TEXT_CLR)
    ax.set_xlim(0, max(counts + [1]) + 2)

    return make_canvas(fig, parent)


# ── Chart 4: Monthly Trend Line ───────────────────────────────────────────────

def monthly_trend_chart(parent) -> FigureCanvasTkAgg:
    # Last 6 months
    now    = datetime.now()
    months, totals = [], []
    for i in range(5, -1, -1):
        m  = (now.month - i - 1) % 12 + 1
        y  = now.year - ((now.month - i - 1) // 12)
        data = db.get_monthly_report(y, m)
        total = sum(r["present"] for r in data)
        months.append(f"{y}-{m:02d}")
        totals.append(total)

    fig = Figure(figsize=(6, 3.2), facecolor=BG, tight_layout=True)
    ax  = fig.add_subplot(111)
    ax.set_facecolor(PANEL)

    ax.plot(months, totals, color=PALETTE[2], linewidth=2.5,
            marker="o", markersize=6, markerfacecolor="white",
            markeredgecolor=PALETTE[2], markeredgewidth=2)
    ax.fill_between(months, totals, alpha=0.15, color=PALETTE[2])

    for x, y in zip(months, totals):
        ax.annotate(str(y), (x, y), textcoords="offset points",
                    xytext=(0, 6), ha="center", color=TEXT_CLR, fontsize=8)

    _style_ax(ax, "Monthly Attendance Trend (Last 6 Months)")
    ax.set_xlabel("Month", color=TEXT_CLR)
    ax.set_ylabel("Total Sessions", color=TEXT_CLR)
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=30, ha="right")

    return make_canvas(fig, parent)
