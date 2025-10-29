import gradio as gr
from util import js, Color
import pandas as pd
from trading_floor import names, lastnames, short_model_names
import plotly.express as px
from accounts import Account
from database import read_log

# ==================================================
# 🎨 THEME DEFINITIONS
# ==================================================
DARK_CSS = """
<style>
body {
    background-color: #0b132b;
    color: #f8f9fa;
    font-family: 'Inter', sans-serif;
}
.gradio-container {
    background-color: #0b132b !important;
}
.gr-row, .gr-column {
    background-color: transparent !important;
}
.gr-html {
    background-color: #1c2541 !important;
    border-radius: 12px;
    padding: 10px;
    box-shadow: 0 0 15px rgba(0, 191, 166, 0.3);
}
.dataframe-fix-small, .dataframe-fix {
    background-color: #1c2541 !important;
    color: #f8f9fa !important;
    border-radius: 10px;
}
.dataframe-fix-small th, .dataframe-fix th {
    background-color: #3a506b !important;
}
.plotly {
    background-color: #3a506b !important;
    border-radius: 10px;
}
</style>
"""

LIGHT_CSS = """
<style>
body {
    background-color: #f9fafb;
    color: #1a1a1a;
    font-family: 'Inter', sans-serif;
}
.gradio-container {
    background-color: #ffffff !important;
}
.gr-row, .gr-column {
    background-color: transparent !important;
}
.gr-html {
    background-color: #ffffff !important;
    border-radius: 12px;
    padding: 10px;
    box-shadow: 0 0 10px rgba(0,0,0,0.1);
}
.dataframe-fix-small, .dataframe-fix {
    background-color: #f5f5f5 !important;
    color: #1a1a1a !important;
    border-radius: 10px;
}
.dataframe-fix-small th, .dataframe-fix th {
    background-color: #e6e6e6 !important;
}
.plotly {
    background-color: #f0f4f8 !important;
    border-radius: 10px;
}
</style>
"""

# ==================================================
# 🔵 LOG COLOR MAP
# ==================================================
mapper = {
    "trace": "#e0e0e0",
    "agent": "#5bc0be",
    "function": "#a3e635",
    "generation": "#ffbe0b",
    "response": "#ff5bc0",
    "account": "#ff4b5c",
}


# ==================================================
# 🧩 TRADER CLASS
# ==================================================
class Trader:
    def __init__(self, name: str, lastname: str, model_name: str):
        self.name = name
        self.lastname = lastname
        self.model_name = model_name
        self.account = Account.get(name)

    def reload(self):
        self.account = Account.get(self.name)

    def get_title(self) -> str:
        return f"<div style='text-align: center;font-size:34px;'>{self.name}<span style='color:#888;font-size:24px;'> ({self.model_name}) - {self.lastname}</span></div>"

    def get_portfolio_value_df(self) -> pd.DataFrame:
        df = pd.DataFrame(self.account.portfolio_value_time_series, columns=["datetime", "value"])
        df["datetime"] = pd.to_datetime(df["datetime"])
        return df

    def get_portfolio_value_chart(self, theme="Dark"):
        df = self.get_portfolio_value_df()
        fig = px.line(df, x="datetime", y="value")

        if theme == "Dark":
            paper_color, plot_color, text_color = "#1c2541", "#3a506b", "#f8f9fa"
        else:
            paper_color, plot_color, text_color = "#ffffff", "#f0f4f8", "#1a1a1a"

        margin = dict(l=40, r=20, t=20, b=40)
        fig.update_layout(
            height=300,
            margin=margin,
            xaxis_title=None,
            yaxis_title=None,
            paper_bgcolor=paper_color,
            plot_bgcolor=plot_color,
            font=dict(color=text_color),
        )
        fig.update_xaxes(tickformat="%m/%d", tickangle=45, tickfont=dict(size=8))
        fig.update_yaxes(tickfont=dict(size=8), tickformat=",.0f")
        return fig

    def get_holdings_df(self) -> pd.DataFrame:
        holdings = self.account.get_holdings()
        if not holdings:
            return pd.DataFrame(columns=["Symbol", "Quantity"])
        return pd.DataFrame(
            [{"Symbol": symbol, "Quantity": quantity} for symbol, quantity in holdings.items()]
        )

    def get_transactions_df(self) -> pd.DataFrame:
        transactions = self.account.list_transactions()
        if not transactions:
            return pd.DataFrame(columns=["Timestamp", "Symbol", "Quantity", "Price", "Rationale"])
        return pd.DataFrame(transactions)

    def get_portfolio_value(self) -> str:
        portfolio_value = self.account.calculate_portfolio_value() or 0.0
        pnl = self.account.calculate_profit_loss(portfolio_value) or 0.0
        color = "#00ff85" if pnl >= 0 else "#ff4b5c"
        emoji = "⬆" if pnl >= 0 else "⬇"
        return f"""
        <div style='
            text-align: center;
            background-color: rgba(28,37,65,0.8);
            border-radius: 12px;
            padding: 10px;
        '>
            <span style='font-size:32px;'>${portfolio_value:,.0f}</span>
            <span style='font-size:24px; color:{color};'>&nbsp;&nbsp;&nbsp;{emoji}&nbsp;${pnl:,.0f}</span>
        </div>
        """

    def get_logs(self, previous=None) -> str:
        logs = read_log(self.name, last_n=13)
        response = ""
        for log in logs:
            timestamp, type, message = log
            color = mapper.get(type, "#f8f9fa")
            response += f"<span style='color:{color}'>{timestamp} : [{type}] {message}</span><br/>"
        response = f"<div style='height:250px; overflow-y:auto; padding:8px;'>{response}</div>"
        if response != previous:
            return response
        return gr.update()


# ==================================================
# 🧠 TRADER VIEW CLASS
# ==================================================
class TraderView:
    def __init__(self, trader: Trader):
        self.trader = trader

    def make_ui(self, theme_state):
        with gr.Column():
            gr.HTML(self.trader.get_title())
            with gr.Row():
                gr.HTML(self.trader.get_portfolio_value)
            with gr.Row():
                gr.Plot(lambda theme=theme_state.value: self.trader.get_portfolio_value_chart(theme))
            with gr.Row(variant="panel"):
                gr.HTML(self.trader.get_logs)
            with gr.Row():
                gr.Dataframe(
                    value=self.trader.get_holdings_df,
                    label="Holdings",
                    headers=["Symbol", "Quantity"],
                    elem_classes=["dataframe-fix-small"],
                )
            with gr.Row():
                gr.Dataframe(
                    value=self.trader.get_transactions_df,
                    label="Recent Transactions",
                    headers=["Timestamp", "Symbol", "Quantity", "Price", "Rationale"],
                    elem_classes=["dataframe-fix"],
                )


# ==================================================
# 🚀 MAIN UI CREATION WITH THEME SWITCHER
# ==================================================
def create_ui():
    traders = [
        Trader(trader_name, lastname, model_name)
        for trader_name, lastname, model_name in zip(names, lastnames, short_model_names)
    ]

    with gr.Blocks(title="Trading Dashboard", js=js, theme=gr.themes.Soft(primary_hue="teal")) as ui:
        theme_state = gr.State("Dark")
        css_holder = gr.HTML(DARK_CSS)

        def switch_theme(theme):
            return LIGHT_CSS if theme == "Light" else DARK_CSS

        with gr.Row():
            gr.Markdown("## 🧠 Agentic Traders Dashboard")
            theme_selector = gr.Dropdown(["Dark", "Light"], value="Dark", label="Theme", interactive=True)

        theme_selector.change(fn=switch_theme, inputs=theme_selector, outputs=css_holder)

        with gr.Row():
            for trader in traders:
                TraderView(trader).make_ui(theme_state)

    return ui


if __name__ == "__main__":
    ui = create_ui()
    ui.launch(inbrowser=True)
