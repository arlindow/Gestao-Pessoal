import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
from datetime import datetime, date
import calendar
from collections import defaultdict

# ── Database ──────────────────────────────────────────────────────────────────

DB_PATH = "financeiro.db"

def get_conn():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS transactions (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            date      TEXT NOT NULL,
            type      TEXT NOT NULL,          -- 'receita' or 'despesa'
            category  TEXT NOT NULL,
            desc      TEXT,
            amount    REAL NOT NULL,
            paid      INTEGER DEFAULT 1       -- 1=paid/received, 0=pending
        );
        CREATE TABLE IF NOT EXISTS categories (
            id    INTEGER PRIMARY KEY AUTOINCREMENT,
            name  TEXT UNIQUE NOT NULL,
            type  TEXT NOT NULL               -- 'receita' or 'despesa'
        );
        CREATE TABLE IF NOT EXISTS goals (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            target      REAL NOT NULL,
            current     REAL DEFAULT 0,
            deadline    TEXT,
            created_at  TEXT DEFAULT (date('now'))
        );
        CREATE TABLE IF NOT EXISTS budget (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            category  TEXT NOT NULL,
            month     TEXT NOT NULL,          -- YYYY-MM
            limit_val REAL NOT NULL
        );
    """)

    # Default categories
    defaults = [
        ("Salário", "receita"), ("Freelance", "receita"), ("Investimentos", "receita"),
        ("Outros (Receita)", "receita"),
        ("Moradia", "despesa"), ("Alimentação", "despesa"), ("Transporte", "despesa"),
        ("Saúde", "despesa"), ("Educação", "despesa"), ("Lazer", "despesa"),
        ("Vestuário", "despesa"), ("Contas", "despesa"), ("Outros (Despesa)", "despesa"),
    ]
    for name, t in defaults:
        c.execute("INSERT OR IGNORE INTO categories (name, type) VALUES (?, ?)", (name, t))

    conn.commit()
    conn.close()

# ── Palette & fonts ───────────────────────────────────────────────────────────

BG       = "#0D1117"
BG2      = "#161B22"
BG3      = "#21262D"
ACCENT   = "#00D4AA"
ACCENT2  = "#FF6B6B"
ACCENT3  = "#FFD93D"
TEXT     = "#E6EDF3"
TEXT2    = "#8B949E"
GREEN    = "#3FB950"
RED      = "#F85149"
BLUE     = "#58A6FF"
BORDER   = "#30363D"

FONT_H1  = ("Courier New", 22, "bold")
FONT_H2  = ("Courier New", 14, "bold")
FONT_H3  = ("Courier New", 11, "bold")
FONT_MD  = ("Courier New", 10)
FONT_SM  = ("Courier New", 9)
FONT_NUM = ("Courier New", 18, "bold")

# ── Helpers ───────────────────────────────────────────────────────────────────

def fmt_brl(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def today_str():
    return date.today().isoformat()

def this_month():
    return date.today().strftime("%Y-%m")

# ── Main App ──────────────────────────────────────────────────────────────────

class FinanceApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("💰 Gestão Financeira Pessoal")
        self.geometry("1200x750")
        self.minsize(1000, 650)
        self.configure(bg=BG)
        self.resizable(True, True)

        self._style_ttk()
        self._build_ui()
        self.show_page("dashboard")

    # ── TTK Style ─────────────────────────────────────────────────────────────

    def _style_ttk(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG2, foreground=TEXT, fieldbackground=BG3,
                     font=FONT_MD, borderwidth=0, relief="flat")
        s.configure("Treeview", background=BG2, foreground=TEXT,
                     fieldbackground=BG2, rowheight=28, font=FONT_MD)
        s.configure("Treeview.Heading", background=BG3, foreground=ACCENT,
                     font=FONT_H3, relief="flat")
        s.map("Treeview", background=[("selected", BG3)],
              foreground=[("selected", ACCENT)])
        s.configure("TScrollbar", background=BG3, troughcolor=BG,
                     arrowcolor=TEXT2, borderwidth=0)
        s.configure("TCombobox", fieldbackground=BG3, background=BG3,
                     selectbackground=BG3, selectforeground=TEXT,
                     arrowcolor=ACCENT)
        s.map("TCombobox", fieldbackground=[("readonly", BG3)])
        s.configure("TEntry", fieldbackground=BG3, insertcolor=TEXT)
        s.configure("TNotebook", background=BG, tabmargins=0)
        s.configure("TNotebook.Tab", background=BG3, foreground=TEXT2,
                     padding=(14, 6), font=FONT_H3)
        s.map("TNotebook.Tab", background=[("selected", BG2)],
              foreground=[("selected", ACCENT)])

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # Sidebar
        self.sidebar = tk.Frame(self, bg=BG2, width=200)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # Main area
        self.main = tk.Frame(self, bg=BG)
        self.main.pack(side="left", fill="both", expand=True)

        self._build_sidebar()
        self.pages = {}

    def _build_sidebar(self):
        # Logo
        logo_frame = tk.Frame(self.sidebar, bg=BG2, pady=20)
        logo_frame.pack(fill="x")
        tk.Label(logo_frame, text="◈ FINANZ", font=FONT_H1,
                 fg=ACCENT, bg=BG2).pack()
        tk.Label(logo_frame, text="gestão pessoal", font=FONT_SM,
                 fg=TEXT2, bg=BG2).pack()

        tk.Frame(self.sidebar, bg=BORDER, height=1).pack(fill="x", padx=16)

        nav_items = [
            ("dashboard", "▦  Dashboard"),
            ("lancamentos","⊕  Lançamentos"),
            ("extrato",    "≡  Extrato"),
            ("metas",      "◎  Metas"),
            ("relatorios", "◈  Relatórios"),
            ("config",     "⚙  Configurações"),
        ]
        self.nav_btns = {}
        for page, label in nav_items:
            btn = tk.Button(
                self.sidebar, text=label, anchor="w",
                font=FONT_H3, fg=TEXT2, bg=BG2,
                activeforeground=ACCENT, activebackground=BG3,
                relief="flat", bd=0, padx=20, pady=12, cursor="hand2",
                command=lambda p=page: self.show_page(p)
            )
            btn.pack(fill="x")
            self.nav_btns[page] = btn

        # Month selector at bottom
        tk.Frame(self.sidebar, bg=BG2).pack(fill="both", expand=True)
        tk.Frame(self.sidebar, bg=BORDER, height=1).pack(fill="x", padx=16)
        month_frame = tk.Frame(self.sidebar, bg=BG2, pady=12)
        month_frame.pack(fill="x")
        tk.Label(month_frame, text="MÊS DE REFERÊNCIA", font=FONT_SM,
                 fg=TEXT2, bg=BG2).pack()

        now = date.today()
        months = []
        for i in range(11, -1, -1):
            m = now.month - i
            y = now.year
            while m <= 0:
                m += 12; y -= 1
            months.append(f"{y}-{m:02d}")

        self.month_var = tk.StringVar(value=this_month())
        cb = ttk.Combobox(month_frame, textvariable=self.month_var,
                          values=months, state="readonly", width=12,
                          font=FONT_MD)
        cb.pack(pady=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self._refresh_current())

        tk.Label(month_frame, text=f"Hoje: {today_str()}", font=FONT_SM,
                 fg=TEXT2, bg=BG2).pack()

    def show_page(self, page):
        # Update sidebar highlight
        for p, btn in self.nav_btns.items():
            btn.configure(fg=ACCENT if p == page else TEXT2,
                          bg=BG3 if p == page else BG2)

        # Clear main area
        for w in self.main.winfo_children():
            w.destroy()

        self.current_page = page
        builders = {
            "dashboard":    self._page_dashboard,
            "lancamentos":  self._page_lancamentos,
            "extrato":      self._page_extrato,
            "metas":        self._page_metas,
            "relatorios":   self._page_relatorios,
            "config":       self._page_config,
        }
        builders[page]()

    def _refresh_current(self):
        self.show_page(self.current_page)

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE: DASHBOARD
    # ══════════════════════════════════════════════════════════════════════════

    def _page_dashboard(self):
        month = self.month_var.get()
        conn = get_conn(); c = conn.cursor()

        c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='receita' AND strftime('%Y-%m',date)=? AND paid=1", (month,))
        receitas = c.fetchone()[0]
        c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='despesa' AND strftime('%Y-%m',date)=? AND paid=1", (month,))
        despesas = c.fetchone()[0]
        saldo = receitas - despesas

        c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='despesa' AND strftime('%Y-%m',date)=? AND paid=0", (month,))
        pendentes = c.fetchone()[0]

        # Category breakdown
        c.execute("""SELECT category, SUM(amount) FROM transactions
                     WHERE type='despesa' AND strftime('%Y-%m',date)=? AND paid=1
                     GROUP BY category ORDER BY 2 DESC LIMIT 5""", (month,))
        top_desp = c.fetchall()

        # Recent transactions
        c.execute("""SELECT date,type,category,desc,amount,paid FROM transactions
                     WHERE strftime('%Y-%m',date)=? ORDER BY date DESC, id DESC LIMIT 8""", (month,))
        recentes = c.fetchall()

        # Monthly trend last 6 months
        c.execute("""SELECT strftime('%Y-%m',date), type, SUM(amount)
                     FROM transactions WHERE paid=1
                     GROUP BY strftime('%Y-%m',date), type
                     ORDER BY 1""")
        trend_raw = c.fetchall()
        conn.close()

        # ── Header ───────────────────────────────────────────────────────────
        header = tk.Frame(self.main, bg=BG, pady=20, padx=24)
        header.pack(fill="x")
        y, m = month.split("-")
        month_name = calendar.month_name[int(m)]
        tk.Label(header, text=f"Dashboard Arlindo Wilson {month_name} {y}",
                 font=FONT_H1, fg=TEXT, bg=BG).pack(side="left")
        tk.Button(header, text="+ Novo Lançamento", font=FONT_H3,
                  fg=BG, bg=ACCENT, relief="flat", padx=16, pady=6,
                  cursor="hand2",
                  command=lambda: self.show_page("lancamentos")).pack(side="right")

        # ── KPI Cards ─────────────────────────────────────────────────────────
        cards_frame = tk.Frame(self.main, bg=BG, padx=24)
        cards_frame.pack(fill="x")

        kpis = [
            ("RECEITAS", fmt_brl(receitas), GREEN, "↑"),
            ("DESPESAS", fmt_brl(despesas), RED, "↓"),
            ("SALDO",    fmt_brl(saldo), ACCENT if saldo >= 0 else RED, "◈"),
            ("PENDENTES",fmt_brl(pendentes), ACCENT3, "⏳"),
        ]
        for i, (title, value, color, icon) in enumerate(kpis):
            card = tk.Frame(cards_frame, bg=BG2, bd=0, relief="flat",
                            padx=20, pady=16)
            card.grid(row=0, column=i, padx=6, pady=4, sticky="nsew")
            cards_frame.columnconfigure(i, weight=1)

            tk.Label(card, text=f"{icon} {title}", font=FONT_SM,
                     fg=TEXT2, bg=BG2).pack(anchor="w")
            tk.Label(card, text=value, font=FONT_NUM,
                     fg=color, bg=BG2).pack(anchor="w", pady=4)

            # Progress bar for balance ratio
            if title == "SALDO" and receitas > 0:
                ratio = max(0, min(1, saldo / receitas))
                bar_bg = tk.Frame(card, bg=BORDER, height=4)
                bar_bg.pack(fill="x", pady=(4, 0))
                bar_fill = tk.Frame(bar_bg, bg=color, height=4,
                                    width=int(ratio * 200))
                bar_fill.place(x=0, y=0)

        # ── Content Row ───────────────────────────────────────────────────────
        content = tk.Frame(self.main, bg=BG, padx=24)
        content.pack(fill="both", expand=True, pady=16)
        content.columnconfigure(0, weight=2)
        content.columnconfigure(1, weight=1)

        # Recent transactions
        left = tk.Frame(content, bg=BG2, padx=16, pady=14)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(left, text="ÚLTIMAS TRANSAÇÕES", font=FONT_H3,
                 fg=ACCENT, bg=BG2).pack(anchor="w")
        tk.Frame(left, bg=BORDER, height=1).pack(fill="x", pady=8)

        cols = ("Data", "Tipo", "Categoria", "Descrição", "Valor")
        tree = ttk.Treeview(left, columns=cols, show="headings", height=8)
        for col, w in zip(cols, [90, 70, 120, 160, 100]):
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor="center" if col != "Descrição" else "w")

        for row in recentes:
            dt, tp, cat, desc, amt, paid = row
            tag = "rec" if tp == "receita" else "desp"
            display = fmt_brl(amt) if tp == "receita" else f"-{fmt_brl(amt)}"
            pend = " ⏳" if not paid else ""
            tree.insert("", "end", values=(dt, "▲" if tp=="receita" else "▼",
                                            cat, (desc or "")[:24]+pend, display),
                        tags=(tag,))

        tree.tag_configure("rec", foreground=GREEN)
        tree.tag_configure("desp", foreground=RED)
        tree.pack(fill="both", expand=True)

        # Top despesas
        right = tk.Frame(content, bg=BG2, padx=16, pady=14)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        tk.Label(right, text="TOP DESPESAS", font=FONT_H3,
                 fg=ACCENT, bg=BG2).pack(anchor="w")
        tk.Frame(right, bg=BORDER, height=1).pack(fill="x", pady=8)

        if top_desp:
            max_v = top_desp[0][1]
            for cat, val in top_desp:
                row_f = tk.Frame(right, bg=BG2)
                row_f.pack(fill="x", pady=3)
                tk.Label(row_f, text=cat, font=FONT_SM, fg=TEXT2, bg=BG2,
                         width=16, anchor="w").pack(side="left")
                tk.Label(row_f, text=fmt_brl(val), font=FONT_SM,
                         fg=RED, bg=BG2).pack(side="right")
                pct = val / max_v if max_v > 0 else 0
                bar_bg = tk.Frame(right, bg=BORDER, height=6)
                bar_bg.pack(fill="x", pady=(0, 4))
                bar_bg.update_idletasks()
                w = bar_bg.winfo_reqwidth()
                tk.Frame(bar_bg, bg=RED, height=6,
                         width=max(4, int(pct * w))).place(x=0, y=0)
        else:
            tk.Label(right, text="Sem despesas neste mês",
                     font=FONT_SM, fg=TEXT2, bg=BG2).pack(pady=20)

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE: LANÇAMENTOS
    # ══════════════════════════════════════════════════════════════════════════

    def _page_lancamentos(self):
        conn = get_conn(); c = conn.cursor()
        c.execute("SELECT name FROM categories WHERE type='receita' ORDER BY name")
        cats_rec = [r[0] for r in c.fetchall()]
        c.execute("SELECT name FROM categories WHERE type='despesa' ORDER BY name")
        cats_desp = [r[0] for r in c.fetchall()]
        conn.close()

        # ── Header ───────────────────────────────────────────────────────────
        header = tk.Frame(self.main, bg=BG, pady=20, padx=24)
        header.pack(fill="x")
        tk.Label(header, text="⊕ Novo Lançamento", font=FONT_H1,
                 fg=TEXT, bg=BG).pack(side="left")

        # ── Form ──────────────────────────────────────────────────────────────
        form_outer = tk.Frame(self.main, bg=BG, padx=24)
        form_outer.pack(fill="both", expand=True)
        form_outer.columnconfigure(0, weight=1)
        form_outer.columnconfigure(1, weight=1)

        # Type selector
        type_var = tk.StringVar(value="despesa")
        type_frame = tk.Frame(form_outer, bg=BG2, pady=12)
        type_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))

        def _make_type_btn(parent, text, value, color):
            def _select():
                type_var.set(value)
                for b in type_btns:
                    b.configure(bg=BG3, fg=TEXT2)
                btn.configure(bg=color, fg=BG)
                _update_cats()
            btn = tk.Button(parent, text=text, font=FONT_H3,
                            fg=TEXT2, bg=BG3, relief="flat",
                            padx=24, pady=10, cursor="hand2",
                            command=_select)
            return btn

        type_btns = []
        btn_desp = _make_type_btn(type_frame, "▼  DESPESA", "despesa", RED)
        btn_desp.pack(side="left", padx=(16, 8))
        btn_rec = _make_type_btn(type_frame, "▲  RECEITA", "receita", GREEN)
        btn_rec.pack(side="left")
        type_btns = [btn_desp, btn_rec]
        btn_desp.configure(bg=RED, fg=BG)  # default

        tk.Label(type_frame, text="Selecione o tipo de lançamento",
                 font=FONT_SM, fg=TEXT2, bg=BG2).pack(side="right", padx=16)

        def _input_row(parent, r, label, widget_factory):
            tk.Label(parent, text=label, font=FONT_SM, fg=TEXT2,
                     bg=BG2, anchor="w").grid(row=r*2, column=0,
                     columnspan=2, sticky="w", padx=16, pady=(10, 2))
            w = widget_factory(parent)
            w.grid(row=r*2+1, column=0, columnspan=2, sticky="ew",
                   padx=16, pady=(0, 4))
            return w

        left_col = tk.Frame(form_outer, bg=BG2, padx=8, pady=8)
        left_col.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        left_col.columnconfigure(0, weight=1)

        right_col = tk.Frame(form_outer, bg=BG2, padx=8, pady=8)
        right_col.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        right_col.columnconfigure(0, weight=1)

        # Left column fields
        def _mk_entry(p):
            e = tk.Entry(p, font=FONT_MD, bg=BG3, fg=TEXT, insertbackground=TEXT,
                         relief="flat", bd=0)
            return e

        tk.Label(left_col, text="DATA", font=FONT_SM, fg=TEXT2, bg=BG2,
                 anchor="w").grid(row=0, column=0, sticky="w", padx=8, pady=(10,2))
        date_entry = tk.Entry(left_col, font=FONT_MD, bg=BG3, fg=TEXT,
                              insertbackground=TEXT, relief="flat", bd=0)
        date_entry.insert(0, today_str())
        date_entry.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 4),
                        ipady=8)

        tk.Label(left_col, text="VALOR (R$)", font=FONT_SM, fg=TEXT2, bg=BG2,
                 anchor="w").grid(row=2, column=0, sticky="w", padx=8, pady=(10,2))
        amount_entry = tk.Entry(left_col, font=FONT_H2, bg=BG3, fg=ACCENT,
                                insertbackground=ACCENT, relief="flat", bd=0)
        amount_entry.grid(row=3, column=0, sticky="ew", padx=8, pady=(0, 4),
                          ipady=10)

        tk.Label(left_col, text="DESCRIÇÃO", font=FONT_SM, fg=TEXT2, bg=BG2,
                 anchor="w").grid(row=4, column=0, sticky="w", padx=8, pady=(10,2))
        desc_entry = tk.Entry(left_col, font=FONT_MD, bg=BG3, fg=TEXT,
                              insertbackground=TEXT, relief="flat", bd=0)
        desc_entry.grid(row=5, column=0, sticky="ew", padx=8, pady=(0, 4),
                        ipady=8)

        # Right column
        tk.Label(right_col, text="CATEGORIA", font=FONT_SM, fg=TEXT2, bg=BG2,
                 anchor="w").grid(row=0, column=0, sticky="w", padx=8, pady=(10,2))
        cat_var = tk.StringVar()
        cat_cb = ttk.Combobox(right_col, textvariable=cat_var, state="readonly",
                              font=FONT_MD)
        cat_cb.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 4), ipady=6)

        def _update_cats():
            tp = type_var.get()
            cat_cb["values"] = cats_desp if tp == "despesa" else cats_rec
            cat_var.set(cats_desp[0] if tp == "despesa" else cats_rec[0])

        btn_rec.configure(command=lambda: [type_var.set("receita"),
                                            btn_rec.configure(bg=GREEN, fg=BG),
                                            btn_desp.configure(bg=BG3, fg=TEXT2),
                                            _update_cats()])
        btn_desp.configure(command=lambda: [type_var.set("despesa"),
                                             btn_desp.configure(bg=RED, fg=BG),
                                             btn_rec.configure(bg=BG3, fg=TEXT2),
                                             _update_cats()])
        _update_cats()

        tk.Label(right_col, text="STATUS", font=FONT_SM, fg=TEXT2, bg=BG2,
                 anchor="w").grid(row=2, column=0, sticky="w", padx=8, pady=(10,2))
        paid_var = tk.IntVar(value=1)
        status_frame = tk.Frame(right_col, bg=BG2)
        status_frame.grid(row=3, column=0, sticky="w", padx=8, pady=(0, 4))
        for val, lbl in [(1, "✓  Pago/Recebido"), (0, "⏳  Pendente")]:
            tk.Radiobutton(status_frame, text=lbl, variable=paid_var, value=val,
                           font=FONT_MD, fg=TEXT, bg=BG2, selectcolor=BG3,
                           activebackground=BG2, activeforeground=ACCENT).pack(
                           side="left", padx=8)

        tk.Label(right_col, text="REPETIR", font=FONT_SM, fg=TEXT2, bg=BG2,
                 anchor="w").grid(row=4, column=0, sticky="w", padx=8, pady=(10,2))
        repeat_var = tk.StringVar(value="Não repetir")
        repeat_cb = ttk.Combobox(right_col, textvariable=repeat_var, state="readonly",
                                  values=["Não repetir","Repetir 2x","Repetir 3x",
                                          "Repetir 6x","Repetir 12x"],
                                  font=FONT_MD)
        repeat_cb.grid(row=5, column=0, sticky="ew", padx=8, pady=(0, 4), ipady=6)

        # Submit button
        def _save():
            try:
                dt = date_entry.get().strip()
                datetime.strptime(dt, "%Y-%m-%d")
            except:
                messagebox.showerror("Erro", "Data inválida! Use AAAA-MM-DD")
                return
            try:
                amt = float(amount_entry.get().replace(",", "."))
                if amt <= 0: raise ValueError
            except:
                messagebox.showerror("Erro", "Valor inválido!")
                return
            cat = cat_var.get()
            if not cat:
                messagebox.showerror("Erro", "Selecione uma categoria!")
                return

            reps_map = {"Não repetir": 1,"Repetir 2x": 2,"Repetir 3x": 3,
                        "Repetir 6x": 6,"Repetir 12x": 12}
            reps = reps_map[repeat_var.get()]

            conn = get_conn(); c = conn.cursor()
            d = datetime.strptime(dt, "%Y-%m-%d")
            for i in range(reps):
                new_d = d.replace(month=((d.month - 1 + i) % 12) + 1,
                                  year=d.year + (d.month - 1 + i) // 12)
                c.execute("INSERT INTO transactions (date,type,category,desc,amount,paid) "
                          "VALUES (?,?,?,?,?,?)",
                          (new_d.strftime("%Y-%m-%d"), type_var.get(), cat,
                           desc_entry.get().strip(), amt, paid_var.get()))
            conn.commit(); conn.close()

            # Reset form
            amount_entry.delete(0, "end")
            desc_entry.delete(0, "end")
            messagebox.showinfo("Sucesso", f"{'Lançamento salvo' if reps==1 else f'{reps} lançamentos salvos'} com sucesso!")
            self.show_page("extrato")

        btn_frame = tk.Frame(form_outer, bg=BG, pady=16)
        btn_frame.grid(row=2, column=0, columnspan=2, sticky="ew")
        tk.Button(btn_frame, text="SALVAR LANÇAMENTO", font=FONT_H2,
                  fg=BG, bg=ACCENT, relief="flat", padx=32, pady=12,
                  cursor="hand2", command=_save).pack(side="left", padx=(0, 8))
        tk.Button(btn_frame, text="Limpar", font=FONT_H3,
                  fg=TEXT2, bg=BG2, relief="flat", padx=16, pady=12,
                  cursor="hand2",
                  command=lambda: [date_entry.delete(0,"end"),
                                   date_entry.insert(0,today_str()),
                                   amount_entry.delete(0,"end"),
                                   desc_entry.delete(0,"end")]).pack(side="left")

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE: EXTRATO
    # ══════════════════════════════════════════════════════════════════════════

    def _page_extrato(self):
        month = self.month_var.get()

        header = tk.Frame(self.main, bg=BG, pady=20, padx=24)
        header.pack(fill="x")
        y, m = month.split("-")
        tk.Label(header, text=f"≡ Extrato — {calendar.month_name[int(m)]} {y}",
                 font=FONT_H1, fg=TEXT, bg=BG).pack(side="left")

        # Filters
        filter_frame = tk.Frame(self.main, bg=BG2, padx=16, pady=10)
        filter_frame.pack(fill="x", padx=24, pady=(0, 8))

        type_filter = tk.StringVar(value="todos")
        tk.Label(filter_frame, text="FILTRO:", font=FONT_SM, fg=TEXT2,
                 bg=BG2).pack(side="left")
        for val, lbl, col in [("todos","Todos",TEXT),("receita","Receitas",GREEN),
                                ("despesa","Despesas",RED),("pendente","Pendentes",ACCENT3)]:
            tk.Radiobutton(filter_frame, text=lbl, variable=type_filter, value=val,
                           font=FONT_SM, fg=col, bg=BG2, selectcolor=BG3,
                           activebackground=BG2, activeforeground=ACCENT,
                           command=lambda: _load()).pack(side="left", padx=8)

        # Table
        table_frame = tk.Frame(self.main, bg=BG, padx=24)
        table_frame.pack(fill="both", expand=True)

        cols = ("ID", "Data", "Tipo", "Categoria", "Descrição", "Valor", "Status")
        tree = ttk.Treeview(table_frame, columns=cols, show="headings",
                            selectmode="browse")
        widths = [40, 90, 70, 120, 200, 110, 80]
        for col, w in zip(cols, widths):
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor="center" if col not in ("Descrição","Categoria") else "w")

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)

        def _load():
            tree.delete(*tree.get_children())
            conn = get_conn(); c = conn.cursor()
            filt = type_filter.get()
            if filt == "todos":
                c.execute("""SELECT id,date,type,category,desc,amount,paid
                             FROM transactions WHERE strftime('%Y-%m',date)=?
                             ORDER BY date DESC, id DESC""", (month,))
            elif filt == "pendente":
                c.execute("""SELECT id,date,type,category,desc,amount,paid
                             FROM transactions WHERE strftime('%Y-%m',date)=? AND paid=0
                             ORDER BY date DESC, id DESC""", (month,))
            else:
                c.execute("""SELECT id,date,type,category,desc,amount,paid
                             FROM transactions WHERE strftime('%Y-%m',date)=? AND type=?
                             ORDER BY date DESC, id DESC""", (month, filt))
            rows = c.fetchall()
            conn.close()

            for row in rows:
                rid, dt, tp, cat, desc, amt, paid = row
                tag = "rec" if tp == "receita" else "desp"
                sign = "+" if tp == "receita" else "-"
                status = "✓ Pago" if paid else "⏳ Pendente"
                tree.insert("", "end", iid=str(rid),
                            values=(rid, dt, "▲ Receita" if tp=="receita" else "▼ Despesa",
                                    cat, desc or "", f"{sign}{fmt_brl(amt)}", status),
                            tags=(tag,))

            tree.tag_configure("rec", foreground=GREEN)
            tree.tag_configure("desp", foreground=RED)

        _load()

        # Action buttons
        action_frame = tk.Frame(self.main, bg=BG, padx=24, pady=12)
        action_frame.pack(fill="x")

        def _edit():
            sel = tree.selection()
            if not sel: return
            rid = int(sel[0])
            conn = get_conn(); c = conn.cursor()
            c.execute("SELECT * FROM transactions WHERE id=?", (rid,))
            row = c.fetchone(); conn.close()
            if row:
                _edit_dialog(rid, row)

        def _delete():
            sel = tree.selection()
            if not sel: return
            rid = int(sel[0])
            if messagebox.askyesno("Confirmar", "Excluir este lançamento?"):
                conn = get_conn()
                conn.execute("DELETE FROM transactions WHERE id=?", (rid,))
                conn.commit(); conn.close()
                _load()

        def _toggle_paid():
            sel = tree.selection()
            if not sel: return
            rid = int(sel[0])
            conn = get_conn(); c = conn.cursor()
            c.execute("SELECT paid FROM transactions WHERE id=?", (rid,))
            row = c.fetchone()
            if row:
                conn.execute("UPDATE transactions SET paid=? WHERE id=?",
                             (1 - row[0], rid))
                conn.commit()
            conn.close()
            _load()

        def _edit_dialog(rid, row):
            win = tk.Toplevel(self)
            win.title("Editar Lançamento")
            win.configure(bg=BG2)
            win.geometry("400x320")
            win.grab_set()

            fields = [("Data", row[1]), ("Valor", str(row[5])),
                      ("Categoria", row[3]), ("Descrição", row[4] or "")]
            entries = {}
            for i, (lbl, val) in enumerate(fields):
                tk.Label(win, text=lbl, font=FONT_SM, fg=TEXT2, bg=BG2).grid(
                    row=i*2, column=0, sticky="w", padx=16, pady=(10,0))
                e = tk.Entry(win, font=FONT_MD, bg=BG3, fg=TEXT,
                             insertbackground=TEXT, relief="flat", bd=0)
                e.insert(0, val)
                e.grid(row=i*2+1, column=0, sticky="ew", padx=16, ipady=6)
                entries[lbl] = e
            win.columnconfigure(0, weight=1)

            def _save_edit():
                try:
                    datetime.strptime(entries["Data"].get(), "%Y-%m-%d")
                    amt = float(entries["Valor"].get().replace(",","."))
                except:
                    messagebox.showerror("Erro", "Dados inválidos!")
                    return
                conn = get_conn()
                conn.execute("""UPDATE transactions SET date=?,amount=?,category=?,desc=?
                                WHERE id=?""",
                             (entries["Data"].get(), amt, entries["Categoria"].get(),
                              entries["Descrição"].get(), rid))
                conn.commit(); conn.close()
                win.destroy(); _load()

            tk.Button(win, text="Salvar", font=FONT_H3, fg=BG, bg=ACCENT,
                      relief="flat", padx=16, pady=8, command=_save_edit).grid(
                      row=9, column=0, pady=12)

        for text, cmd, color in [
            ("✏ Editar", _edit, BLUE),
            ("⚡ Alternar Pago", _toggle_paid, ACCENT3),
            ("✕ Excluir", _delete, RED),
        ]:
            tk.Button(action_frame, text=text, font=FONT_SM, fg=BG,
                      bg=color, relief="flat", padx=12, pady=6,
                      cursor="hand2", command=cmd).pack(side="left", padx=4)

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE: METAS
    # ══════════════════════════════════════════════════════════════════════════

    def _page_metas(self):
        header = tk.Frame(self.main, bg=BG, pady=20, padx=24)
        header.pack(fill="x")
        tk.Label(header, text="◎ Metas Financeiras", font=FONT_H1,
                 fg=TEXT, bg=BG).pack(side="left")

        def _add_goal():
            win = tk.Toplevel(self)
            win.title("Nova Meta")
            win.configure(bg=BG2)
            win.geometry("380x300")
            win.grab_set()

            fields = [("Nome da Meta", ""), ("Valor Alvo (R$)", ""),
                      ("Valor Atual (R$)", "0"), ("Prazo (AAAA-MM-DD)", "")]
            entries = {}
            for i, (lbl, val) in enumerate(fields):
                tk.Label(win, text=lbl, font=FONT_SM, fg=TEXT2, bg=BG2).grid(
                    row=i*2, column=0, sticky="w", padx=16, pady=(10,0))
                e = tk.Entry(win, font=FONT_MD, bg=BG3, fg=TEXT,
                             insertbackground=TEXT, relief="flat", bd=0)
                e.insert(0, val)
                e.grid(row=i*2+1, column=0, sticky="ew", padx=16, ipady=6)
                entries[lbl] = e
            win.columnconfigure(0, weight=1)

            def _save():
                try:
                    target = float(entries["Valor Alvo (R$)"].get().replace(",","."))
                    current = float(entries["Valor Atual (R$)"].get().replace(",","."))
                except:
                    messagebox.showerror("Erro", "Valores inválidos!")
                    return
                name = entries["Nome da Meta"].get().strip()
                deadline = entries["Prazo (AAAA-MM-DD)"].get().strip() or None
                if not name:
                    messagebox.showerror("Erro", "Nome obrigatório!")
                    return
                conn = get_conn()
                conn.execute("INSERT INTO goals (name,target,current,deadline) VALUES (?,?,?,?)",
                             (name, target, current, deadline))
                conn.commit(); conn.close()
                win.destroy(); self.show_page("metas")

            tk.Button(win, text="Criar Meta", font=FONT_H3, fg=BG, bg=ACCENT,
                      relief="flat", padx=16, pady=8, command=_save).grid(
                      row=9, column=0, pady=12)

        tk.Button(header, text="+ Nova Meta", font=FONT_H3,
                  fg=BG, bg=ACCENT, relief="flat", padx=16, pady=6,
                  cursor="hand2", command=_add_goal).pack(side="right")

        # Goals list
        conn = get_conn(); c = conn.cursor()
        c.execute("SELECT id,name,target,current,deadline FROM goals ORDER BY id DESC")
        goals = c.fetchall(); conn.close()

        scroll_canvas = tk.Canvas(self.main, bg=BG, highlightthickness=0)
        scroll_canvas.pack(fill="both", expand=True, padx=24, pady=8)
        vsb = ttk.Scrollbar(self.main, orient="vertical",
                            command=scroll_canvas.yview)
        scroll_canvas.configure(yscrollcommand=vsb.set)

        inner = tk.Frame(scroll_canvas, bg=BG)
        scroll_canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: scroll_canvas.configure(
            scrollregion=scroll_canvas.bbox("all")))

        if not goals:
            tk.Label(inner, text="Nenhuma meta cadastrada.\nCrie sua primeira meta financeira!",
                     font=FONT_H2, fg=TEXT2, bg=BG, justify="center").pack(pady=60)
        else:
            for gid, name, target, current, deadline in goals:
                pct = min(1.0, current / target) if target > 0 else 0
                card = tk.Frame(inner, bg=BG2, padx=20, pady=16)
                card.pack(fill="x", pady=6)

                # Header row
                top = tk.Frame(card, bg=BG2)
                top.pack(fill="x")
                tk.Label(top, text=name, font=FONT_H2, fg=TEXT, bg=BG2).pack(side="left")
                color = GREEN if pct >= 1 else (ACCENT if pct > 0.5 else ACCENT3)
                tk.Label(top, text=f"{pct*100:.0f}%", font=FONT_H2,
                         fg=color, bg=BG2).pack(side="right")

                # Values
                mid = tk.Frame(card, bg=BG2)
                mid.pack(fill="x", pady=6)
                tk.Label(mid, text=f"Atual: {fmt_brl(current)}", font=FONT_MD,
                         fg=GREEN, bg=BG2).pack(side="left")
                tk.Label(mid, text=f"Meta: {fmt_brl(target)}", font=FONT_MD,
                         fg=TEXT2, bg=BG2).pack(side="left", padx=16)
                if deadline:
                    tk.Label(mid, text=f"Prazo: {deadline}", font=FONT_MD,
                             fg=ACCENT3, bg=BG2).pack(side="left")
                falta = max(0, target - current)
                tk.Label(mid, text=f"Faltam: {fmt_brl(falta)}", font=FONT_MD,
                         fg=TEXT2, bg=BG2).pack(side="right")

                # Progress bar
                bar_bg = tk.Frame(card, bg=BORDER, height=12)
                bar_bg.pack(fill="x")
                bar_bg.update_idletasks()
                bar_fill = tk.Frame(bar_bg, bg=color, height=12)
                bar_fill.place(x=0, y=0, relwidth=pct)

                # Buttons
                btn_row = tk.Frame(card, bg=BG2, pady=6)
                btn_row.pack(fill="x")

                def _deposit(gid=gid, current=current, target=target):
                    val = simpledialog.askfloat("Depositar", "Valor a adicionar (R$):",
                                                minvalue=0.01)
                    if val:
                        conn = get_conn()
                        conn.execute("UPDATE goals SET current=MIN(target,current+?) WHERE id=?",
                                     (val, gid))
                        conn.commit(); conn.close()
                        self.show_page("metas")

                def _del_goal(gid=gid):
                    if messagebox.askyesno("Excluir", "Excluir esta meta?"):
                        conn = get_conn()
                        conn.execute("DELETE FROM goals WHERE id=?", (gid,))
                        conn.commit(); conn.close()
                        self.show_page("metas")

                tk.Button(btn_row, text="+ Depositar", font=FONT_SM,
                          fg=BG, bg=GREEN, relief="flat", padx=10, pady=4,
                          cursor="hand2", command=_deposit).pack(side="left", padx=(0,6))
                tk.Button(btn_row, text="✕ Excluir", font=FONT_SM,
                          fg=BG, bg=RED, relief="flat", padx=10, pady=4,
                          cursor="hand2", command=_del_goal).pack(side="left")

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE: RELATÓRIOS
    # ══════════════════════════════════════════════════════════════════════════

    def _page_relatorios(self):
        month = self.month_var.get()
        conn = get_conn(); c = conn.cursor()

        # Monthly trend
        c.execute("""SELECT strftime('%Y-%m',date) as mo, type, SUM(amount)
                     FROM transactions WHERE paid=1
                     GROUP BY mo, type ORDER BY mo DESC LIMIT 24""")
        trend_raw = c.fetchall()

        # Category breakdown for month
        c.execute("""SELECT category, type, SUM(amount) FROM transactions
                     WHERE strftime('%Y-%m',date)=? AND paid=1
                     GROUP BY category, type ORDER BY 3 DESC""", (month,))
        cats_data = c.fetchall()

        conn.close()

        header = tk.Frame(self.main, bg=BG, pady=20, padx=24)
        header.pack(fill="x")
        tk.Label(header, text="◈ Relatórios", font=FONT_H1, fg=TEXT, bg=BG).pack(side="left")

        # Content
        content = tk.Frame(self.main, bg=BG, padx=24)
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=1)
        content.columnconfigure(1, weight=1)

        # Trend table
        left = tk.Frame(content, bg=BG2, padx=16, pady=14)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(left, text="HISTÓRICO MENSAL", font=FONT_H3,
                 fg=ACCENT, bg=BG2).pack(anchor="w")
        tk.Frame(left, bg=BORDER, height=1).pack(fill="x", pady=8)

        # Build monthly data
        monthly = defaultdict(lambda: {"receita": 0, "despesa": 0})
        for mo, tp, val in trend_raw:
            monthly[mo][tp] = val

        months_sorted = sorted(monthly.keys(), reverse=True)[:12]

        cols = ("Mês", "Receitas", "Despesas", "Saldo")
        tree = ttk.Treeview(left, columns=cols, show="headings", height=12)
        for col, w in zip(cols, [80, 120, 120, 120]):
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor="center")

        for mo in months_sorted:
            rec = monthly[mo]["receita"]
            desp = monthly[mo]["despesa"]
            sal = rec - desp
            tag = "pos" if sal >= 0 else "neg"
            tree.insert("", "end", values=(mo, fmt_brl(rec), fmt_brl(desp), fmt_brl(sal)),
                        tags=(tag,))
        tree.tag_configure("pos", foreground=GREEN)
        tree.tag_configure("neg", foreground=RED)
        tree.pack(fill="both", expand=True)

        # Category table
        right = tk.Frame(content, bg=BG2, padx=16, pady=14)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        tk.Label(right, text=f"CATEGORIAS — {month}", font=FONT_H3,
                 fg=ACCENT, bg=BG2).pack(anchor="w")
        tk.Frame(right, bg=BORDER, height=1).pack(fill="x", pady=8)

        cols2 = ("Categoria", "Tipo", "Total")
        tree2 = ttk.Treeview(right, columns=cols2, show="headings", height=12)
        for col, w in zip(cols2, [160, 80, 120]):
            tree2.heading(col, text=col)
            tree2.column(col, width=w, anchor="center" if col != "Categoria" else "w")

        total_rec = total_desp = 0
        for cat, tp, val in cats_data:
            tag = "rec" if tp == "receita" else "desp"
            tree2.insert("", "end", values=(cat, "▲" if tp=="receita" else "▼", fmt_brl(val)),
                         tags=(tag,))
            if tp == "receita": total_rec += val
            else: total_desp += val

        tree2.insert("", "end", values=("", "", ""))
        tree2.insert("", "end", values=("TOTAL RECEITAS", "", fmt_brl(total_rec)), tags=("rec",))
        tree2.insert("", "end", values=("TOTAL DESPESAS", "", fmt_brl(total_desp)), tags=("desp",))
        tree2.insert("", "end", values=("SALDO", "", fmt_brl(total_rec - total_desp)),
                     tags=("pos" if total_rec >= total_desp else "neg",))
        tree2.tag_configure("rec", foreground=GREEN)
        tree2.tag_configure("desp", foreground=RED)
        tree2.tag_configure("pos", foreground=ACCENT)
        tree2.tag_configure("neg", foreground=RED)
        tree2.pack(fill="both", expand=True)

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE: CONFIGURAÇÕES
    # ══════════════════════════════════════════════════════════════════════════

    def _page_config(self):
        header = tk.Frame(self.main, bg=BG, pady=20, padx=24)
        header.pack(fill="x")
        tk.Label(header, text="⚙ Configurações", font=FONT_H1, fg=TEXT, bg=BG).pack(side="left")

        content = tk.Frame(self.main, bg=BG, padx=24)
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=1)
        content.columnconfigure(1, weight=1)

        # Categories manager
        left = tk.Frame(content, bg=BG2, padx=16, pady=14)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(left, text="CATEGORIAS", font=FONT_H3, fg=ACCENT, bg=BG2).pack(anchor="w")
        tk.Frame(left, bg=BORDER, height=1).pack(fill="x", pady=8)

        conn = get_conn(); c = conn.cursor()
        c.execute("SELECT id, name, type FROM categories ORDER BY type, name")
        cats = c.fetchall(); conn.close()

        cols = ("Nome", "Tipo")
        cat_tree = ttk.Treeview(left, columns=cols, show="headings", height=12)
        for col, w in zip(cols, [160, 100]):
            cat_tree.heading(col, text=col)
            cat_tree.column(col, width=w, anchor="w" if col=="Nome" else "center")

        for cid, name, tp in cats:
            cat_tree.insert("", "end", iid=str(cid), values=(name, tp),
                            tags=("rec" if tp=="receita" else "desp",))
        cat_tree.tag_configure("rec", foreground=GREEN)
        cat_tree.tag_configure("desp", foreground=RED)
        cat_tree.pack(fill="both", expand=True)

        cat_btn_frame = tk.Frame(left, bg=BG2, pady=8)
        cat_btn_frame.pack(fill="x")

        new_cat_entry = tk.Entry(cat_btn_frame, font=FONT_MD, bg=BG3, fg=TEXT,
                                 insertbackground=TEXT, relief="flat", bd=0,
                                 width=16)
        new_cat_entry.pack(side="left", padx=(0, 6), ipady=6)
        new_cat_entry.insert(0, "Nome da categoria")

        cat_type_var = tk.StringVar(value="despesa")
        ttk.Combobox(cat_btn_frame, textvariable=cat_type_var,
                     values=["despesa","receita"], state="readonly",
                     width=8, font=FONT_SM).pack(side="left", padx=(0,6))

        def _add_cat():
            name = new_cat_entry.get().strip()
            tp = cat_type_var.get()
            if not name or name == "Nome da categoria":
                return
            conn = get_conn()
            try:
                conn.execute("INSERT INTO categories (name,type) VALUES (?,?)", (name, tp))
                conn.commit()
            except: messagebox.showerror("Erro", "Categoria já existe!")
            conn.close()
            self.show_page("config")

        def _del_cat():
            sel = cat_tree.selection()
            if not sel: return
            cid = int(sel[0])
            if messagebox.askyesno("Confirmar", "Excluir esta categoria?"):
                conn = get_conn()
                conn.execute("DELETE FROM categories WHERE id=?", (cid,))
                conn.commit(); conn.close()
                self.show_page("config")

        tk.Button(cat_btn_frame, text="+ Adicionar", font=FONT_SM, fg=BG,
                  bg=ACCENT, relief="flat", padx=10, pady=4,
                  cursor="hand2", command=_add_cat).pack(side="left")
        tk.Button(cat_btn_frame, text="Excluir", font=FONT_SM, fg=BG,
                  bg=RED, relief="flat", padx=10, pady=4,
                  cursor="hand2", command=_del_cat).pack(side="left", padx=6)

        # Info / backup
        right = tk.Frame(content, bg=BG2, padx=16, pady=14)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        tk.Label(right, text="INFORMAÇÕES", font=FONT_H3, fg=ACCENT, bg=BG2).pack(anchor="w")
        tk.Frame(right, bg=BORDER, height=1).pack(fill="x", pady=8)

        conn = get_conn(); c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM transactions")
        total_trans = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM goals")
        total_goals = c.fetchone()[0]
        c.execute("SELECT MIN(date), MAX(date) FROM transactions")
        date_range = c.fetchone(); conn.close()

        infos = [
            ("Total de lançamentos", str(total_trans)),
            ("Total de metas", str(total_goals)),
            ("Primeiro lançamento", date_range[0] or "—"),
            ("Último lançamento", date_range[1] or "—"),
            ("Banco de dados", "financeiro.db"),
            ("Versão", "1.0.0"),
        ]
        for k, v in infos:
            row_f = tk.Frame(right, bg=BG2)
            row_f.pack(fill="x", pady=4)
            tk.Label(row_f, text=k, font=FONT_SM, fg=TEXT2, bg=BG2).pack(side="left")
            tk.Label(row_f, text=v, font=FONT_SM, fg=TEXT, bg=BG2).pack(side="right")

        tk.Frame(right, bg=BORDER, height=1).pack(fill="x", pady=16)

        def _clear_month():
            month = self.month_var.get()
            if messagebox.askyesno("⚠ Atenção",
                f"Excluir TODOS os lançamentos de {month}?\nEsta ação é irreversível!"):
                conn = get_conn()
                conn.execute("DELETE FROM transactions WHERE strftime('%Y-%m',date)=?", (month,))
                conn.commit(); conn.close()
                messagebox.showinfo("OK", "Lançamentos excluídos.")
                self.show_page("dashboard")

        tk.Button(right, text="⚠ Limpar mês atual", font=FONT_SM,
                  fg=BG, bg=RED, relief="flat", padx=16, pady=8,
                  cursor="hand2", command=_clear_month).pack(pady=8)

# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    app = FinanceApp()
    app.mainloop()