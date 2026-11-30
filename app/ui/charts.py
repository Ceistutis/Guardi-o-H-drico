from zoneinfo import ZoneInfo
import plotly.graph_objects as go
import streamlit as st
from app.core.models import TelemetryReading

LOCAL_TZ = ZoneInfo("America/Sao_Paulo")
MONO = "JetBrains Mono, ui-monospace, Consolas, monospace"
INK, MUT, LINE = "#0F172A", "#64748B", "#E3E7EC"
PRI, BAD = "#0E7490", "#B91C1C"


def style_chart(fig: go.Figure, y_title: str) -> go.Figure:
    escuro = st.session_state.get("escuro", False)
    fundo, linha, texto = ("#151B23", "#2A3441", "#94A3B8") if escuro else ("#FFFFFF", LINE, MUT)
    fig.update_layout(
        height=250, margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor=fundo, plot_bgcolor=fundo,
        font=dict(color=texto, family=MONO, size=11),
        xaxis=dict(showgrid=True, gridcolor=linha, linecolor=linha, ticks="outside", tickcolor=linha, title=None),
        yaxis=dict(title=dict(text=y_title, font=dict(size=10)), gridcolor=linha, zeroline=True,
                   zerolinecolor=linha, rangemode="tozero", ticks="outside", tickcolor=linha),
        showlegend=False, hovermode="x unified",
        hoverlabel=dict(font=dict(family=MONO)),
    )
    return fig


def flow_chart(readings: list[TelemetryReading], vazao_max: float | None = None,
               limiar: float | None = None) -> go.Figure:
    # Uma lacuna de comunicação não vira uma linha contínua de medições.
    x, y = [], []
    previous = None
    for reading in readings:
        if previous and (reading.measured_at_utc - previous).total_seconds() > 5:
            x.append(reading.measured_at_utc.astimezone(LOCAL_TZ))
            y.append(None)
        x.append(reading.measured_at_utc.astimezone(LOCAL_TZ))
        y.append(reading.flow_l_min)
        previous = reading.measured_at_utc
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines", connectgaps=False,
                              line=dict(color=PRI, width=2), fill="tozeroy",
                              fillcolor="rgba(14,116,144,.08)",
                              hovertemplate="%{y:.2f} L/min<extra></extra>"))
    topo = max((v for v in y if v is not None), default=0)
    escala = max(2.0, topo * 1.25)
    # A linha de máximo só aparece quando a vazão chega a 40% dela; senão achataria o gráfico.
    if vazao_max and topo >= vazao_max * 0.4:
        escala = max(escala, vazao_max * 1.1)
        fig.add_hline(y=vazao_max, line=dict(color=BAD, width=1, dash="dash"),
                      annotation_text=f"máx. circuito {vazao_max:.1f}".replace(".", ","),
                      annotation_position="top left", annotation_font=dict(color=BAD, size=10))
    if limiar:
        fig.add_hline(y=limiar, line=dict(color=MUT, width=1, dash="dot"),
                      annotation_text="limiar de fluxo", annotation_position="bottom right",
                      annotation_font=dict(color=MUT, size=10))
    fig.update_xaxes(tickformat="%H:%M:%S")
    fig.update_yaxes(range=[0, escala])
    return style_chart(fig, "L/min")


def daily_chart(rows: list[dict]) -> go.Figure:
    fig = go.Figure(go.Bar(x=[str(r["Data"]) for r in rows], y=[r["Volume (L)"] for r in rows],
                          marker_color=PRI, width=.5,
                          hovertemplate="%{y:.1f} L<extra></extra>"))
    fig.update_xaxes(type="category", ticktext=[r["Data"].strftime("%d/%m") for r in rows],
                     tickvals=[str(r["Data"]) for r in rows], showgrid=False)
    return style_chart(fig, "litros/dia")
