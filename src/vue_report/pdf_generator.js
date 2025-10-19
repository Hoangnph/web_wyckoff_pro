// PDF Generator - Simple and Reliable
export function generatePDFContent(symbol, summary, recommendations, df, signals, conclusionTitle, conclusionItems, nextSteps, lastCloseFmt, lastEventScoreFmt, riskOn, highVol, phaseVi, trLow, trHigh, trConf, chartImageUrl = null) {
  const html = `
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <title>${symbol} Wyckoff Analysis</title>
  <style>
    body {
      font-family: Arial, sans-serif;
      margin: 20px;
      line-height: 1.6;
      color: #333;
    }
    .header {
      text-align: center;
      margin-bottom: 30px;
      border-bottom: 2px solid #333;
      padding-bottom: 20px;
    }
    .header h1 {
      margin: 0;
      font-size: 24px;
      color: #333;
    }
    .header p {
      margin: 5px 0 0 0;
      color: #666;
      font-size: 14px;
    }
    .section {
      margin-bottom: 25px;
      page-break-inside: avoid;
    }
    .section h2 {
      color: #555;
      border-bottom: 1px solid #ddd;
      padding-bottom: 5px;
      margin-bottom: 15px;
      font-size: 18px;
    }
    .section h3 {
      color: #666;
      margin: 15px 0 10px 0;
      font-size: 16px;
    }
    .grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px;
      margin: 15px 0;
    }
    .card {
      border: 1px solid #ddd;
      border-radius: 8px;
      padding: 15px;
      margin-bottom: 15px;
      background: #f9f9f9;
    }
    .badge {
      display: inline-block;
      padding: 4px 8px;
      border-radius: 4px;
      font-size: 12px;
      font-weight: bold;
    }
    .bull { background: #e8f5e9; color: #1b5e20; }
    .bear { background: #ffebee; color: #b71c1c; }
    .neutral { background: #eceff1; color: #37474f; }
    ul {
      margin: 10px 0;
      padding-left: 20px;
    }
    li {
      margin-bottom: 5px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      margin: 15px 0;
    }
    th, td {
      padding: 8px;
      border: 1px solid #ddd;
      text-align: left;
    }
    th {
      background: #f5f5f5;
      font-weight: bold;
    }
    .chart-placeholder {
      border: 2px dashed #ccc;
      padding: 40px;
      text-align: center;
      margin: 20px 0;
      background: #f9f9f9;
    }
    .small {
      font-size: 12px;
      color: #666;
    }
    .muted {
      color: #666;
    }
    @media print {
      body { margin: 0; }
      .section { page-break-inside: avoid; }
    }
  </style>
</head>
<body>
  <div class="header">
    <h1>${symbol} Wyckoff Analysis</h1>
    <p>Nguồn: summary/analysis CSV | Ngày tạo: ${new Date().toLocaleDateString('vi-VN')}</p>
  </div>
  
  <div class="section">
    <h2>Trạng thái & Định hướng</h2>
    <div class="card">
      <p><strong>Last close:</strong> ${lastCloseFmt}</p>
      <p><strong>Event score (latest):</strong> ${lastEventScoreFmt}</p>
      <p><strong>Risk regime:</strong> ${riskOn ? 'Risk-On' : 'Risk-Off'}</p>
      <p><strong>Volatility:</strong> ${highVol ? 'High' : 'Normal'}</p>
      <p><strong>Pha (ước lượng):</strong> ${phaseVi}</p>
    </div>
  </div>
  
  <div class="section">
    <h2>Trading Range (TR)</h2>
    <div class="card">
      <p><strong>TR Low:</strong> ${trLow == null ? '—' : (trLow / 1000).toFixed(2)}</p>
      <p><strong>TR High:</strong> ${trHigh == null ? '—' : (trHigh / 1000).toFixed(2)}</p>
      <p><strong>Confidence:</strong> ${trConf.toFixed(2)}</p>
    </div>
  </div>
  
  <div class="section">
    <h2>Biểu đồ Phân tích</h2>
    ${chartImageUrl ? `
      <div style="text-align: center; margin: 20px 0;">
        <img src="${chartImageUrl}" style="max-width: 100%; height: auto; border: 1px solid #ddd; border-radius: 8px;" alt="Biểu đồ Wyckoff Analysis" />
        <p class="small muted">Biểu đồ Wyckoff Analysis với các điểm đánh dấu events</p>
      </div>
    ` : `
      <div class="chart-placeholder">
        <p><strong>Biểu đồ Wyckoff Analysis</strong></p>
        <p class="small">Biểu đồ tương tác với các điểm đánh dấu Wyckoff events</p>
        <p class="small">SMA200, TR boundaries, và volume analysis</p>
      </div>
    `}
  </div>
  
  <div class="section">
    <h2>Kết luận xu hướng & Hành động hiện tại</h2>
    <div class="card">
      <p><strong>${conclusionTitle}</strong></p>
      <ul>
        ${conclusionItems.map(item => `<li>${item}</li>`).join('')}
      </ul>
      <p class="muted small">Gợi ý dựa trên heuristic Wyckoff, cần tự chịu trách nhiệm và xác nhận thêm bằng quản trị rủi ro.</p>
    </div>
  </div>
  
  <div class="section">
    <h2>Phân tích Wyckoff chi tiết</h2>
    <div class="card">
      <div class="grid">
        <div>
          <h3>Pha hiện tại</h3>
          <p><strong>${recommendations.wyckoff_phase}</strong></p>
          <p>Vị trí trong TR: ${(recommendations.position_in_tr * 100).toFixed(1)}%</p>
          <p>Mức rủi ro: ${recommendations.risk_level}</p>
        </div>
        <div>
          <h3>Khuyến nghị</h3>
          <ul>
            ${recommendations.recommendations.map(rec => `<li>${rec}</li>`).join('')}
          </ul>
        </div>
      </div>
      <div>
        <h3>Các bước tiếp theo</h3>
        <ul>
          ${recommendations.next_steps.map(step => `<li>${step}</li>`).join('')}
        </ul>
      </div>
    </div>
  </div>
  
  <div class="section">
    <h2>Khuyến nghị các bước tiếp theo</h2>
    <div class="card">
      <ul>
        ${nextSteps.map(s => `<li>${s}</li>`).join('')}
      </ul>
      <p class="muted small">Mẹo: ghi nhật ký giao dịch, đặt cảnh báo giá tại TR High/Low và các mốc SMA200/AVWAP quan trọng.</p>
    </div>
  </div>
  
  <div class="section">
    <h2>Tín hiệu gần đây (Top ${Math.min(signals.length, 10)})</h2>
    <table>
      <thead>
        <tr>
          <th>Ngày</th>
          <th>Tín hiệu</th>
          <th>Điểm</th>
        </tr>
      </thead>
      <tbody>
        ${signals.slice(0, 10).map(signal => `
          <tr>
            <td>${signal.date}</td>
            <td>${signal.name}</td>
            <td>${signal.score.toFixed(2)}</td>
          </tr>
        `).join('')}
      </tbody>
    </table>
  </div>
  
  <div class="section">
    <h2>Phương pháp & Thuật ngữ</h2>
    <div class="card">
      <h3>Glossary (Wyckoff & Kỹ thuật)</h3>
      <ul class="small">
        <li><b>TR (Trading Range)</b>: Vùng đi ngang xác định bởi TR Low/High; nền tảng pha tích lũy/phân phối.</li>
        <li><b>SC/BC</b>: Nến climax biên độ rất rộng với volume lớn; thường khởi tạo TR.</li>
        <li><b>AR</b>: Nhịp hồi/phản ứng đầu tiên sau Climax; giúp xác định biên TR còn lại.</li>
        <li><b>ST</b>: Test lại biên TR với biên độ hẹp và volume giảm; đánh giá cung/cầu.</li>
        <li><b>Spring/Test</b>: Undercut nhẹ TR Low rồi đóng quay lại TR; Test xác nhận hấp thụ cung.</li>
        <li><b>Upthrust</b>: Breakout giả khỏi TR High rồi đóng lại TR; Test xác nhận hấp thụ cầu.</li>
        <li><b>SOS/SOW</b>: Breakout thật khỏi TR với volume tăng; xác nhận xu hướng mới.</li>
        <li><b>LPSY/LPS</b>: Điểm cuối cùng để bán/mua trước khi breakout; cơ hội tốt nhất.</li>
        <li><b>Back-up</b>: Hồi về test lại breakout level; cơ hội tham gia xu hướng.</li>
        <li><b>SMA200</b>: Moving average 200 ngày; hỗ trợ/kháng cự quan trọng.</li>
        <li><b>ATR%</b>: Average True Range %; đo lường volatility.</li>
        <li><b>Volume Z-score</b>: So sánh volume hiện tại với trung bình; xác nhận strength.</li>
      </ul>
    </div>
  </div>
</body>
</html>
  `;
  
  return html;
}

export function downloadPDF(html, filename) {
  const blob = new Blob([html], { type: 'text/html' });
  const url = URL.createObjectURL(blob);
  
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  
  URL.revokeObjectURL(url);
}

export function printPDF(html) {
  const printWindow = window.open('', '_blank');
  printWindow.document.write(html);
  printWindow.document.close();
  
  printWindow.onload = function() {
    printWindow.print();
    printWindow.close();
  };
}
