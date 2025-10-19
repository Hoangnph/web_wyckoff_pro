from __future__ import annotations

import base64
import io
from datetime import datetime
from typing import Any, Dict, List, Tuple, Optional

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd


def _fig_to_base64_png(fig: plt.Figure) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", dpi=160)
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("ascii")


def _plot_candlestick_with_volume(
    df: pd.DataFrame, tr_low: float | None, tr_high: float | None, title: str
) -> Tuple[str, str]:
    prices = df.tail(300) if len(df) > 300 else df
    dates = mdates.date2num(prices.index.to_pydatetime())

    fig, (ax_price, ax_vol) = plt.subplots(2, 1, figsize=(12, 8), sharex=True,
                                           gridspec_kw={"height_ratios": [3, 1]})
    ax_price.set_title(title)

    # Candlesticks
    width = 0.6
    up = prices[prices["close"] >= prices["open"]]
    down = prices[prices["close"] < prices["open"]]

    def draw_segment(sub: pd.DataFrame, color: str) -> None:
        xs = mdates.date2num(sub.index.to_pydatetime())
        ax_price.vlines(xs, sub["low"], sub["high"], color=color, linewidth=1)
        ax_price.bar(xs, (sub["close"] - sub["open"]).abs(), bottom=sub[["open", "close"]].min(axis=1),
                     color=color, width=width, align="center", linewidth=0)

    draw_segment(up, "#26a69a")
    draw_segment(down, "#ef5350")

    # SMA200 overlay if present / compute
    sma200 = prices.get("sma200")
    if sma200 is None:
        sma200 = prices["close"].rolling(200, min_periods=50).mean()
    ax_price.plot(prices.index, sma200, color="#ff9800", linewidth=1.2, label="SMA200")

    # TR bands
    if tr_low is not None and tr_high is not None:
        ax_price.axhline(tr_low, color="#ab47bc", linestyle="--", linewidth=1.2, label="TR Low")
        ax_price.axhline(tr_high, color="#5c6bc0", linestyle="--", linewidth=1.2, label="TR High")
        ax_price.legend(loc="upper left")

    # Event markers (use last ~300 for readability)
    markers_legend = []
    def add_event(series_name: str, color: str, label: str) -> None:
        if series_name in prices.columns:
            sel = prices[prices[series_name] > 0.5]
            if not sel.empty:
                xs = sel.index
                ys = sel["close"]
                ax_price.scatter(xs, ys, s=24, color=color, label=label, zorder=5, alpha=0.9)
                markers_legend.append(label)

    add_event("spring_ut", "#7e57c2", "Spring/UT")
    add_event("sos_sow", "#1e88e5", "SOS/SOW")
    add_event("st", "#00897b", "ST")
    add_event("sc_bc", "#d81b60", "SC/BC")
    # keep legend clean
    if markers_legend:
        ax_price.legend(loc="upper left")

    # Volume
    vol_color = ["#26a69a" if c >= o else "#ef5350" for o, c in zip(prices["open"], prices["close"])]
    ax_vol.bar(dates, prices["volume"], color=vol_color, width=0.6, align="center")
    ax_vol.set_ylabel("Volume")

    # X axis formatting
    ax_vol.xaxis_date()
    ax_vol.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax_vol.xaxis.set_major_formatter(mdates.ConciseDateFormatter(mdates.AutoDateLocator()))
    ax_price.grid(True, linestyle=":", linewidth=0.5)
    ax_vol.grid(True, linestyle=":", linewidth=0.5)

    return _fig_to_base64_png(fig), "Biểu đồ nến, khối lượng, SMA200 và dải TR với các điểm đánh dấu sự kiện Wyckoff (SC/BC, ST, Spring/UT, SOS/SOW)."


def _plotly_chart_html(
    df: pd.DataFrame, tr_low: Optional[float], tr_high: Optional[float], title: str
) -> Optional[str]:
    """Create an interactive Plotly chart with hover tooltips. Returns HTML div or None if plotly not available."""
    try:
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
        import plotly.offline as po
    except Exception:
        return None

    prices = df.tail(300) if len(df) > 300 else df
    sma200 = prices.get("sma200")
    if sma200 is None:
        sma200 = prices["close"].rolling(200, min_periods=50).mean()

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.7, 0.3])
    fig.add_trace(
        go.Candlestick(
            x=prices.index,
            open=prices["open"], high=prices["high"], low=prices["low"], close=prices["close"],
            name="Giá",
            increasing_line_color="#26a69a", decreasing_line_color="#ef5350",
            hovertemplate=(
                "<b>%{x|%Y-%m-%d}</b><br>Open: %{open:.2f}<br>High: %{high:.2f}<br>Low: %{low:.2f}<br>Close: %{close:.2f}<extra></extra>"
            ),
        ),
        row=1, col=1,
    )

    fig.add_trace(
        go.Scatter(x=prices.index, y=sma200, mode="lines", line=dict(color="#ff9800", width=1.2), name="SMA200",
                   hovertemplate="SMA200: %{y:.2f}<extra></extra>"),
        row=1, col=1,
    )

    # Volume bars
    fig.add_trace(
        go.Bar(x=prices.index, y=prices["volume"], name="Volume", marker_color=["#26a69a" if c >= o else "#ef5350" for o, c in zip(prices["open"], prices["close"])],
               hovertemplate="%{x|%Y-%m-%d}<br>Volume: %{y:,}<extra></extra>"),
        row=2, col=1,
    )

    # TR bands
    shapes = []
    if tr_low is not None:
        shapes.append(dict(type="line", xref="paper", x0=0, x1=1, yref="y1", y0=tr_low, y1=tr_low, line=dict(color="#ab47bc", dash="dash")))
    if tr_high is not None:
        shapes.append(dict(type="line", xref="paper", x0=0, x1=1, yref="y1", y0=tr_high, y1=tr_high, line=dict(color="#5c6bc0", dash="dash")))

    # Event markers with hover text
    def add_event(col: str, name: str, color: str) -> None:
        if col in prices.columns:
            sel = prices[prices[col] > 0.5]
            if not sel.empty:
                fig.add_trace(
                    go.Scatter(
                        x=sel.index, y=sel["close"], mode="markers",
                        marker=dict(color=color, size=7), name=name,
                        hovertemplate=(
                            f"<b>{name}</b><br>%{{x|%Y-%m-%d}}<br>Close: %{{y:.2f}}<br>Event score: %{{customdata:.2f}}<extra></extra>"
                        ),
                        customdata=sel.get("event_score", 0.0),
                    ),
                    row=1, col=1,
                )

    add_event("sc_bc", "SC/BC", "#d81b60")
    add_event("st", "ST", "#00897b")
    add_event("spring_ut", "Spring/UT", "#7e57c2")
    add_event("sos_sow", "SOS/SOW", "#1e88e5")

    fig.update_layout(title=title, xaxis_rangeslider_visible=False, hovermode="x unified", shapes=shapes,
                      template="plotly_white", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
    fig.update_yaxes(title_text="Giá", row=1, col=1)
    fig.update_yaxes(title_text="Volume", row=2, col=1)

    return po.plot(fig, include_plotlyjs="inline", output_type="div")


def generate_html_report(
    df: pd.DataFrame,
    summary: Dict[str, Any],
    symbol: str,
    out_html_path: str,
) -> None:
    """
    Generate an HTML report with a candlestick+volume chart, TR bands, and summary.
    """
    tr_low = summary.get("tr_low")
    tr_high = summary.get("tr_high")
    title = f"{symbol} - Wyckoff Analysis"
    # Prefer interactive Plotly if available, else fallback to PNG
    plotly_div = _plotly_chart_html(df, tr_low, tr_high, title)
    img_b64, chart_caption = _plot_candlestick_with_volume(df, tr_low, tr_high, title)

    last = df.iloc[-1]
    last_date = df.index[-1].strftime("%Y-%m-%d")
    last_close = float(last["close"])
    event_score = float(last.get("event_score", 0.0))
    risk_on = bool(last.get("risk_on", False))
    high_vol = bool(last.get("high_volatility", False))
    tr_conf = float(summary.get("tr_confidence", 0.0))

    # Simple phase inference (heuristic)
    pos_in_tr = None
    phase_vi = "Trung tính"
    if tr_low is not None and tr_high is not None and tr_high > tr_low:
        pos_in_tr = (last_close - tr_low) / (tr_high - tr_low)
        if pos_in_tr is not None:
            if (pos_in_tr < 0.4) and risk_on:
                phase_vi = "Tích lũy (khả năng)"
            elif (pos_in_tr > 0.6) and not risk_on:
                phase_vi = "Phân phối (khả năng)"
            else:
                phase_vi = "Trong biên TR"

    bias = "Bullish" if risk_on and (tr_high is not None and last_close >= tr_high) else "Neutral"
    if tr_low is not None and last_close < tr_low:
        bias = "Bearish"

    # Recent signals table (top by event_score in last 60)
    recent = df.tail(60).copy()
    signal_rows: List[Tuple[str, str, float]] = []
    def add_rows(col: str, name: str) -> None:
        if col in recent.columns:
            sel = recent[recent[col] > 0.5]
            for dt, r in sel.iterrows():
                score = float(r.get("event_score", 0.0))
                signal_rows.append((dt.strftime("%Y-%m-%d"), name, score))
    add_rows("spring_ut", "Spring/UT")
    add_rows("sos_sow", "SOS/SOW")
    add_rows("st", "ST")
    add_rows("sc_bc", "SC/BC")
    signal_rows.sort(key=lambda x: x[2], reverse=True)
    signal_rows = signal_rows[:12]

    # Narrative recommendations
    narrative_buy = "Theo dõi Spring/Test thành công gần TR Low hoặc phá vỡ SOS qua TR High kèm khối lượng tăng và spread rộng; ưu tiên vào tại nhịp Back-Up/LPS."
    narrative_sell = "Cảnh giác Upthrust/UTAD thất bại gần TR High với khối lượng tăng, hoặc SOW breakdown khỏi TR Low; cơ hội bán/giảm tỷ trọng tại LPSY."

    html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; margin: 24px; color: #222; }}
    .container {{ max-width: 1100px; margin: 0 auto; }}
    .header {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 12px; }}
    .badge {{ display: inline-block; padding: 4px 10px; border-radius: 14px; font-size: 12px; margin-left: 8px; }}
    .bull {{ background: #e8f5e9; color: #1b5e20; }}
    .bear {{ background: #ffebee; color: #b71c1c; }}
    .neutral {{ background: #eceff1; color: #37474f; }}
    .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
    .card {{ border: 1px solid #e0e0e0; border-radius: 10px; padding: 18px; background: #fff; box-shadow: 0 2px 6px rgba(0,0,0,0.04); }}
    .muted {{ color: #666; }}
    img.chart {{ width: 100%; height: auto; border: 1px solid #e0e0e0; border-radius: 8px; }}
    h2 {{ margin: 16px 0 8px; }}
    ul {{ margin: 8px 0 0 20px; }}
    code {{ background: #f5f5f5; padding: 2px 6px; border-radius: 4px; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ text-align: left; padding: 8px; border-bottom: 1px solid #eee; }}
    .section-title {{ font-size: 13px; letter-spacing: .08em; text-transform: uppercase; color: #607d8b; margin: 8px 0; }}
    .small {{ font-size: 12px; }}
  </style>
  <meta name="description" content="Wyckoff analysis report for {symbol}">
  <meta name="generated" content="{datetime.utcnow().isoformat()}Z">
  <meta name="symbol" content="{symbol}">
  <meta name="wyckoff" content="tr_low={tr_low}, tr_high={tr_high}, tr_conf={tr_conf}">
  <meta name="bias" content="{bias}">
  <meta name="event_score" content="{event_score}">
  <meta name="risk_on" content="{risk_on}">
  <meta name="high_volatility" content="{high_vol}">
  <meta name="last_close" content="{last_close}">
  <meta name="last_date" content="{last_date}">
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>{symbol} Wyckoff Analysis</h1>
      <div class="muted">As of {last_date}</div>
    </div>

    <div class="card">
      {('<div class="chart">'+plotly_div+'</div>') if plotly_div else f'<img class="chart" src="data:image/png;base64,{img_b64}" alt="Candlestick chart with TR bands" />'}
      <p class="muted">{chart_caption if not plotly_div else 'Biểu đồ tương tác: di chuột để xem chi tiết nến/sự kiện. Dải TR thể hiện bằng đường đứt đoạn; SMA200 là đường màu cam.'}</p>
    </div>

    <div class="grid">
      <div class="card">
        <h2>Trạng thái & Định hướng
          <span class="badge {('bull' if bias=='Bullish' else ('bear' if bias=='Bearish' else 'neutral'))}">{bias}</span>
        </h2>
        <ul>
          <li>Last close: <b>{last_close:.2f}</b></li>
          <li>Event score (latest): <b>{event_score:.2f}</b></li>
          <li>Risk regime: <b>{'Risk-On' if risk_on else 'Risk-Off'}</b></li>
          <li>Volatility: <b>{'High' if high_vol else 'Normal'}</b></li>
          <li>Pha (ước lượng): <b>{phase_vi}</b></li>
        </ul>
      </div>
      <div class="card">
        <h2>Trading Range (TR)</h2>
        <ul>
          <li>TR Low: <b>{'—' if tr_low is None else f'{tr_low:.2f}'}</b></li>
          <li>TR High: <b>{'—' if tr_high is None else f'{tr_high:.2f}'}</b></li>
          <li>Confidence: <b>{tr_conf:.2f}</b></li>
        </ul>
      </div>
    </div>

    <div class="card">
      <h2>Giải thích theo Wyckoff</h2>
      <ul>
        <li>Phá lên khỏi TR High với spread rộng và khối lượng tăng (SOS) củng cố xu hướng tăng. Nhịp Back-Up/LPS sau SOS là điểm vào rủi ro thấp.</li>
        <li>Undercut TR Low rồi đóng quay lại trong biên (Spring + Test thành công) gợi ý hấp thụ cung trong pha tích lũy.</li>
        <li>Thất bại gần TR High với khối lượng tăng có thể là cung xuất hiện; theo dõi Upthrust/UTAD.</li>
        <li>Event score là tổng hợp có trọng số từ Spring/UT, SOS/SOW, ST, SC/BC, AR (proxied).</li>
      </ul>
      <p class="muted">Báo cáo dùng heuristic theo luật; cần xác nhận thêm bằng bối cảnh thị trường và thanh khoản.</p>
    </div>

    <div class="card">
      <h2>Tín hiệu gần đây</h2>
      <table>
        <thead><tr><th>Ngày</th><th>Sự kiện</th><th>Điểm</th></tr></thead>
        <tbody>
          {''.join(f'<tr><td>{d}</td><td>{n}</td><td>{s:.2f}</td></tr>' for d,n,s in signal_rows) if signal_rows else '<tr><td colspan="3" class="muted">Chưa có tín hiệu nổi bật gần đây</td></tr>'}
        </tbody>
      </table>
    </div>

    <div class="grid">
      <div class="card">
        <h2>Chiến lược theo dõi - Mua</h2>
        <p>{narrative_buy}</p>
      </div>
      <div class="card">
        <h2>Chiến lược theo dõi - Bán/Giảm tỷ trọng</h2>
        <p>{narrative_sell}</p>
      </div>
    </div>

    <div class="card">
      <div class="section-title">Phương pháp & Thuật ngữ</div>
      <h2>Glossary (Wyckoff & Kỹ thuật)</h2>
      <ul class="small">
        <li><b>TR (Trading Range)</b>: Vùng đi ngang sau một xu hướng, xác định bởi biên dưới (TR Low) và biên trên (TR High). Dùng để nhận diện pha tích lũy/phân phối.</li>
        <li><b>SC/BC (Selling/Buying Climax)</b>: Nến biên độ rất rộng với khối lượng lớn kết thúc một xu hướng giảm/tăng; thường khởi tạo TR.</li>
        <li><b>AR (Automatic Rally/Reaction)</b>: Pha hồi/nhịp phản ứng đầu tiên sau Climax, giúp thiết lập biên còn lại của TR.</li>
        <li><b>ST (Secondary Test)</b>: Kiểm tra lại biên TR với biên độ hẹp hơn và khối lượng giảm, đánh giá cung/cầu còn lại.</li>
        <li><b>Spring/Test</b>: Giá chọc thủng nhẹ TR Low rồi đóng quay lại trong TR; Test thành công xác nhận hấp thụ cung (tích lũy).</li>
        <li><b>UT/UTAD</b>: Upthrust (và after distribution) – chọc qua TR High rồi thất bại; thường gặp trong phân phối.</li>
        <li><b>SOS/SOW</b>: Sign of Strength/Weakness – phá vỡ TR theo hướng tăng/giảm với biên độ rộng và khối lượng tăng.</li>
        <li><b>BU/LPS</b>: Back-Up/Last Point of Support – nhịp kiểm định sau SOS, thường là điểm vào rủi ro thấp.</li>
        <li><b>Risk-On/Off</b>: Trạng thái thị trường theo SMA200: Risk-On khi giá trên SMA200 và SMA200 dốc lên.</li>
        <li><b>SMA200</b>: Trung bình động 200 phiên, ước lượng xu hướng dài hạn và chế độ thị trường.</li>
        <li><b>ATR%</b>: Biên độ thực trung bình tương đối, đánh giá mức độ biến động; quá cao → tăng rủi ro.</li>
        <li><b>Event score</b>: Điểm tổng hợp các sự kiện Wyckoff (Spring/UT, SOS/SOW, ST, SC/BC, AR) để ưu tiên quan sát.</li>
      </ul>
      <h2>Hướng dẫn sử dụng</h2>
      <ul class="small">
        <li>Dùng <b>TR</b> để bối cảnh hóa: chờ <b>SOS</b> qua TR High (mua theo xu hướng) hoặc <b>Spring + Test</b> (mua sớm trong tích lũy).</li>
        <li>Ưu tiên điểm vào tại <b>BU/LPS</b> sau SOS, đặt dừng lỗ dưới TR High (đã break) hoặc dưới đáy Spring.</li>
        <li>Tránh mua khi <b>Risk-Off</b> và <b>ATR%</b> quá cao; giảm size lệnh theo biến động.</li>
        <li>Không ra quyết định chỉ dựa một tín hiệu; cần sự đồng thuận của <b>spread</b>, <b>khối lượng</b>, <b>vị trí trong TR</b> và <b>regime</b>.</li>
      </ul>
    </div>
  </div>
</body>
</html>
"""

    with open(out_html_path, "w", encoding="utf-8") as f:
        f.write(html)


