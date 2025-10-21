import asyncio
from playwright.async_api import async_playwright
import json
import os

async def test_pdf_functionality():
    async with async_playwright() as p:
        # Launch browser with popup allowed
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        
        # Navigate to the web app
        await page.goto('http://localhost:8080/index.html')
        
        # Wait for page to load
        await page.wait_for_load_state('networkidle')
        
        # Select HDB symbol
        await page.select_option('#symbolSelect', 'HDB')
        
        # Click load data button
        await page.click('#loadBtn')
        
        # Wait for data to load
        await page.wait_for_timeout(3000)
        
        # Get web data
        web_data = await page.evaluate('''
            () => {
                const symbol = document.getElementById('symbolSelect').value;
                const summary = window.currentData?.summary;
                const recommendations = window.currentData?.recommendations;
                const analysisData = window.currentData?.analysisData;
                
                return {
                    symbol,
                    summary,
                    recommendations,
                    analysisDataLength: analysisData?.length || 0,
                    currentPrice: recommendations?.current_price,
                    trLow: summary?.tr_low,
                    trHigh: summary?.tr_high,
                    trConfidence: summary?.tr_confidence,
                    phase: recommendations?.wyckoff_phase,
                    riskOn: summary?.risk_on,
                    highVol: summary?.high_volatility,
                    eventScore: summary?.last_event_score
                };
            }
        ''')
        
        print("=== WEB DATA ===")
        print(json.dumps(web_data, indent=2, default=str))
        
        # Test PDF download
        print("\n=== TESTING PDF DOWNLOAD ===")
        
        # Check if PDF button exists and is clickable
        pdf_button = await page.query_selector('#downloadPdfBtn')
        if not pdf_button:
            print("❌ PDF button not found!")
            return
        
        print("✅ PDF button found")
        
        # Listen for console messages
        console_messages = []
        page.on('console', lambda msg: console_messages.append(f"{msg.type}: {msg.text}"))
        
        # Listen for new page (PDF preview)
        pdf_page = None
        page_promise = page.wait_for_event('popup')
        
        # Click PDF download button
        print("Clicking PDF button...")
        await page.click('#downloadPdfBtn')
        
        # Wait for PDF page to open
        try:
            pdf_page = await page_promise
            print("✅ PDF page opened successfully!")
        except Exception as e:
            print(f"❌ Failed to wait for popup: {e}")
            # Try alternative approach - get all pages
            pages = context.pages
            if len(pages) > 1:
                pdf_page = pages[-1]  # Get the last opened page
                print("✅ Found PDF page in context pages")
            else:
                print("❌ No additional pages found")
        
        # Check console messages
        if console_messages:
            print("Console messages:")
            for msg in console_messages:
                print(f"  {msg}")
        
        if pdf_page:
            print("PDF page opened successfully!")
            
            # Get PDF content data
            pdf_data = await pdf_page.evaluate('''
                () => {
                    const body = document.body;
                    const text = body.innerText;
                    
                    // Extract key data from PDF
                    const currentPriceMatch = text.match(/Last close: ([\d.]+ VND)/);
                    const trLowMatch = text.match(/TR Low: ([\d.]+ VND)/);
                    const trHighMatch = text.match(/TR High: ([\d.]+ VND)/);
                    const phaseMatch = text.match(/Pha Wyckoff: ([^\\n]+)/);
                    const riskOnMatch = text.match(/Risk regime: (Risk-On|Risk-Off)/);
                    const volatilityMatch = text.match(/Volatility: (High|Normal)/);
                    const eventScoreMatch = text.match(/Event score \\(latest\\): ([\\d.]+)/);
                    
                    return {
                        currentPrice: currentPriceMatch ? currentPriceMatch[1] : null,
                        trLow: trLowMatch ? trLowMatch[1] : null,
                        trHigh: trHighMatch ? trHighMatch[1] : null,
                        phase: phaseMatch ? phaseMatch[1] : null,
                        riskOn: riskOnMatch ? riskOnMatch[1] : null,
                        volatility: volatilityMatch ? volatilityMatch[1] : null,
                        eventScore: eventScoreMatch ? eventScoreMatch[1] : null,
                        textLength: text.length,
                        hasChart: text.includes('Price Chart'),
                        hasPhaseHistory: text.includes('Lịch sử pha Wyckoff'),
                        hasRiskReward: text.includes('Risk/Reward Analysis')
                    };
                }
            ''')
            
            print("=== PDF DATA ===")
            print(json.dumps(pdf_data, indent=2, default=str))
            
            # Compare data
            print("\n=== DATA COMPARISON ===")
            print(f"Current Price - Web: {web_data['currentPrice']}, PDF: {pdf_data['currentPrice']}")
            print(f"TR Low - Web: {web_data['trLow']}, PDF: {pdf_data['trLow']}")
            print(f"TR High - Web: {web_data['trHigh']}, PDF: {pdf_data['trHigh']}")
            print(f"Phase - Web: {web_data['phase']}, PDF: {pdf_data['phase']}")
            print(f"Risk On - Web: {web_data['riskOn']}, PDF: {pdf_data['riskOn']}")
            print(f"High Vol - Web: {web_data['highVol']}, PDF: {pdf_data['volatility']}")
            print(f"Event Score - Web: {web_data['eventScore']}, PDF: {pdf_data['eventScore']}")
            
            # Check for missing data
            print("\n=== MISSING DATA CHECK ===")
            if not pdf_data['hasChart']:
                print("❌ PDF missing chart")
            else:
                print("✅ PDF has chart")
                
            if not pdf_data['hasPhaseHistory']:
                print("❌ PDF missing phase history")
            else:
                print("✅ PDF has phase history")
                
            if not pdf_data['hasRiskReward']:
                print("❌ PDF missing risk/reward analysis")
            else:
                print("✅ PDF has risk/reward analysis")
            
            # Take screenshot of PDF
            await pdf_page.screenshot(path='pdf_preview.png')
            print("📸 PDF screenshot saved as pdf_preview.png")
            
            # Close PDF page
            await pdf_page.close()
        else:
            print("❌ PDF page did not open!")
        
        # Take screenshot of main page
        await page.screenshot(path='web_page.png')
        print("📸 Web page screenshot saved as web_page.png")
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(test_pdf_functionality())
