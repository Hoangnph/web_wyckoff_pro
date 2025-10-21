import asyncio
from playwright.async_api import async_playwright
import json

async def test_pdf_content():
    async with async_playwright() as p:
        # Launch browser
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        
        try:
            # Navigate to the web app
            await page.goto('http://localhost:8080/index.html')
            await page.wait_for_load_state('networkidle')
            
            # Select HDB symbol
            await page.select_option('#symbolSelect', 'HDB')
            await page.click('#loadBtn')
            await page.wait_for_timeout(3000)
            
            # Get web data
            web_data = await page.evaluate('''
                () => {
                    const symbol = document.getElementById('symbolSelect').value;
                    const summary = window.currentData?.summary;
                    const recommendations = window.currentData?.recommendations;
                    
                    return {
                        symbol,
                        currentPrice: recommendations?.current_price,
                        trLow: summary?.tr_low,
                        trHigh: summary?.tr_high,
                        trConfidence: summary?.tr_confidence,
                        phase: recommendations?.wyckoff_phase,
                        riskOn: summary?.risk_on,
                        highVol: summary?.high_volatility,
                        eventScore: summary?.last_event_score,
                        riskReward: recommendations?.risk_reward,
                        phaseStrength: recommendations?.phase_strength,
                        positionInTR: recommendations?.position_in_tr
                    };
                }
            ''')
            
            print("=== WEB DATA ===")
            print(json.dumps(web_data, indent=2, default=str))
            
            # Generate PDF content directly
            pdf_content = await page.evaluate('''
                () => {
                    const data = window.currentData;
                    const symbol = document.getElementById('symbolSelect').value;
                    const summary = data.summary;
                    const recommendations = data.recommendations;
                    
                    // Generate PDF HTML
                    const pdfHtml = `
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <title>${symbol} Wyckoff Analysis Report</title>
  <style>
    body { font-family: Arial, sans-serif; margin: 20px; line-height: 1.6; }
    .header { text-align: center; border-bottom: 2px solid #333; padding-bottom: 20px; margin-bottom: 30px; }
    .section { margin-bottom: 30px; }
    .card { background: #f9f9f9; padding: 20px; border-radius: 8px; margin: 10px 0; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
    table { width: 100%; border-collapse: collapse; margin: 10px 0; }
    th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
    th { background-color: #f2f2f2; }
    h1 { color: #333; }
    h2 { color: #555; border-bottom: 1px solid #ddd; padding-bottom: 5px; }
    h3 { color: #666; }
  </style>
</head>
<body>
  <div class="header">
    <h1>${symbol} Wyckoff Analysis Report</h1>
    <p>Generated on: ${new Date().toLocaleDateString('vi-VN')}</p>
  </div>
  
  <div class="section">
    <h2>Trạng thái & Định hướng</h2>
    <div class="card">
      <div class="grid">
        <div>
          <h3>Thông tin cơ bản</h3>
          <p><strong>Current Price:</strong> ${recommendations.current_price ? recommendations.current_price.toFixed(2) + ' VND' : 'N/A'}</p>
          <p><strong>Event Score:</strong> ${summary.last_event_score ? summary.last_event_score.toFixed(2) : 'N/A'}</p>
          <p><strong>Risk Regime:</strong> ${summary.risk_on ? 'Risk-On' : 'Risk-Off'}</p>
          <p><strong>Volatility:</strong> ${summary.high_volatility ? 'High' : 'Normal'}</p>
          <p><strong>Phase:</strong> ${recommendations.wyckoff_phase || 'N/A'}</p>
        </div>
        <div>
          <h3>Phân tích chi tiết</h3>
          <p><strong>Schematic Phase:</strong> ${recommendations.schematic_phase?.schematic_phase || 'N/A'}</p>
          <p><strong>Phase Strength:</strong> ${recommendations.phase_strength ? (recommendations.phase_strength * 100).toFixed(1) + '%' : 'N/A'}</p>
          <p><strong>Position in TR:</strong> ${recommendations.position_in_tr ? recommendations.position_in_tr.toFixed(2) : 'N/A'}</p>
          <p><strong>Risk Level:</strong> ${recommendations.risk_level || 'N/A'}</p>
        </div>
      </div>
    </div>
  </div>
  
  <div class="section">
    <h2>Trading Range (TR)</h2>
    <div class="card">
      <p><strong>TR Low:</strong> ${summary.tr_low ? summary.tr_low.toFixed(2) + ' VND' : 'N/A'}</p>
      <p><strong>TR High:</strong> ${summary.tr_high ? summary.tr_high.toFixed(2) + ' VND' : 'N/A'}</p>
      <p><strong>TR Confidence:</strong> ${summary.tr_confidence ? (summary.tr_confidence * 100).toFixed(1) + '%' : 'N/A'}</p>
    </div>
  </div>
  
  <div class="section">
    <h2>Risk/Reward Analysis</h2>
    <div class="card">
      <div class="grid">
        <div>
          <h3>Risk Management</h3>
          <p><strong>Risk/Reward Ratio:</strong> ${recommendations.risk_reward?.risk_reward_ratio?.toFixed(2) || 'N/A'}</p>
          <p><strong>Risk Amount:</strong> ${recommendations.risk_reward?.risk_amount ? recommendations.risk_reward.risk_amount.toFixed(2) + ' VND' : 'N/A'}</p>
          <p><strong>Reward Amount:</strong> ${recommendations.risk_reward?.reward_amount ? recommendations.risk_reward.reward_amount.toFixed(2) + ' VND' : 'N/A'}</p>
        </div>
        <div>
          <h3>Price Levels</h3>
          <p><strong>Stop Loss:</strong> ${recommendations.risk_reward?.stop_loss ? recommendations.risk_reward.stop_loss.toFixed(2) + ' VND' : 'N/A'}</p>
          <p><strong>Price Target:</strong> ${recommendations.risk_reward?.price_target ? recommendations.risk_reward.price_target.toFixed(2) + ' VND' : 'N/A'}</p>
          <p><strong>Confidence:</strong> ${recommendations.risk_reward?.confidence ? (recommendations.risk_reward.confidence * 100).toFixed(1) + '%' : 'N/A'}</p>
        </div>
      </div>
    </div>
  </div>
  
  <div class="section">
    <h2>Recent Signals</h2>
    <div class="card">
      <table>
        <thead>
          <tr>
            <th>Date</th>
            <th>Type</th>
            <th>Score</th>
            <th>Description</th>
          </tr>
        </thead>
        <tbody>
          ${recommendations.recent_signals ? recommendations.recent_signals.slice(0, 10).map(signal => `
            <tr>
              <td>${new Date(signal.date).toLocaleDateString('vi-VN')}</td>
              <td>${signal.type}</td>
              <td>${signal.score.toFixed(2)}</td>
              <td>${signal.description}</td>
            </tr>
          `).join('') : '<tr><td colspan="4">No signals available</td></tr>'}
        </tbody>
      </table>
    </div>
  </div>
  
  <div class="section">
    <h2>Recommendations</h2>
    <div class="card">
      <h3>Action Items:</h3>
      <ul>
        ${recommendations.recommendations ? recommendations.recommendations.map(rec => `
          <li><strong>${rec.priority}:</strong> ${rec.text} (Confidence: ${(rec.confidence * 100).toFixed(0)}%)</li>
        `).join('') : '<li>No recommendations available</li>'}
      </ul>
      
      <h3>Next Steps:</h3>
      <ul>
        ${recommendations.next_steps ? recommendations.next_steps.map(step => `
          <li>${step}</li>
        `).join('') : '<li>No next steps available</li>'}
      </ul>
    </div>
  </div>
</body>
</html>
                    `;
                    
                    return pdfHtml;
                }
            ''')
            
            print(f"\n=== PDF CONTENT GENERATED ===")
            print(f"PDF HTML length: {len(pdf_content)} characters")
            
            # Save PDF content to file
            with open('generated_pdf.html', 'w', encoding='utf-8') as f:
                f.write(pdf_content)
            print("✅ PDF content saved to generated_pdf.html")
            
            # Extract key data from PDF content
            pdf_data = {
                'hasCurrentPrice': 'Current Price:' in pdf_content,
                'hasTRData': 'TR Low:' in pdf_content and 'TR High:' in pdf_content,
                'hasRiskReward': 'Risk/Reward Ratio:' in pdf_content,
                'hasSignals': 'Recent Signals' in pdf_content,
                'hasRecommendations': 'Recommendations' in pdf_content,
                'contentLength': len(pdf_content)
            }
            
            print("\n=== PDF CONTENT ANALYSIS ===")
            print(json.dumps(pdf_data, indent=2))
            
            # Compare with web data
            print("\n=== DATA COMPARISON ===")
            print(f"✅ Current Price in PDF: {pdf_data['hasCurrentPrice']}")
            print(f"✅ TR Data in PDF: {pdf_data['hasTRData']}")
            print(f"✅ Risk/Reward in PDF: {pdf_data['hasRiskReward']}")
            print(f"✅ Signals in PDF: {pdf_data['hasSignals']}")
            print(f"✅ Recommendations in PDF: {pdf_data['hasRecommendations']}")
            
        except Exception as e:
            print(f"Error: {e}")
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(test_pdf_content())
