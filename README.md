# 💰 Gestão Financeira Pessoal

Sistema completo de gestão financeira pessoal com Python, Tkinter e SQLite.

---

## 🚀 Como executar

### Direto com Python
```bash
python main.py
```

### Gerar executável (sem precisar do Python instalado)
```bash
python build.py
```
O executável será gerado em `dist/FinanceiroGestao` (Linux/Mac) ou `dist/FinanceiroGestao.exe` (Windows).

---

## 📋 Funcionalidades

| Módulo | Recursos |
|--------|----------|
| **Dashboard** | Cards de resumo, últimas transações, top despesas por categoria |
| **Lançamentos** | Receitas e despesas, categorias, status pago/pendente, repetição automática |
| **Extrato** | Filtros por tipo e status, edição inline, excluir, marcar como pago |
| **Metas** | Metas financeiras com barra de progresso, depósitos parciais |
| **Relatórios** | Histórico mensal, breakdown por categoria, saldo acumulado |
| **Configurações** | Gerenciar categorias, informações do banco, limpeza de dados |

---

## 🗂️ Arquivos

```
financeiro/
├── main.py           ← código principal
├── build.py          ← script para gerar executável
├── requirements.txt  ← dependências
├── README.md         ← este arquivo
└── financeiro.db     ← banco de dados (criado automaticamente)
```

---

## 💡 Dicas

- O banco de dados `financeiro.db` fica na mesma pasta do executável
- Faça backup do `financeiro.db` regularmente para não perder seus dados
- Para migrar para outro PC, copie o executável + o arquivo `financeiro.db`
- O campo **Mês de Referência** (sidebar) filtra todos os dados da tela

---

## 🔧 Requisitos para desenvolvimento

- Python 3.8+
- tkinter (vem embutido)
- sqlite3 (vem embutido)
- pyinstaller (só para gerar o .exe)