const { createApp, ref, computed, onMounted } = Vue;

function fmt(n) { return n == null ? '—' : Number(n).toLocaleString(undefined, { maximumFractionDigits: 2 }); }

createApp({
  setup() {
    const symbol = ref('');
    const summary = ref(null);
    const df = ref([]); // array of rows
    const recommendations = ref(null);
    const trLow = ref(null);
    const trHigh = ref(null);
    const trConf = ref(0);
    const riskOn = ref(false);
    const highVol = ref(false);
    const lastClose = ref(null);
    const lastEventScore = ref(0);
    const phaseHistory = ref([]);
    const signals = ref([]);
    const filteredSignals = ref([]);
    const showOnlyRecent = ref(false);
    const availableSymbols = ref([]);
    const showAllPhases = ref(false);
    let loadTimeout = null;

    function formatDate(dateStr) {
      try {
        const date = new Date(dateStr);
        return date.toLocaleDateString('vi-VN', { 
          day: '2-digit', 
          month: '2-digit', 
          year: 'numeric' 
        });
      } catch (e) {
        return dateStr;
      }
    }

    function getPhaseColor(phase) {
      if (phase.includes('Accumulation')) return 'bg-green-100 text-green-800';
      if (phase.includes('Distribution')) return 'bg-red-100 text-red-800';
      if (phase.includes('Markup')) return 'bg-blue-100 text-blue-800';
      if (phase.includes('Markdown')) return 'bg-yellow-100 text-yellow-800';
      if (phase.includes('Trading Range')) return 'bg-purple-100 text-purple-800';
      return 'bg-gray-100 text-gray-800';
    }
    
    function getPhaseColorForHistory(phase) {
      if (phase.includes('Accumulation')) return 'green';
      if (phase.includes('Distribution')) return 'red';
      if (phase.includes('Markup')) return 'blue';
      if (phase.includes('Markdown')) return 'yellow';
      if (phase.includes('Trading Range')) return 'purple';
      return 'gray';
    }
    
    function getRiskColor(riskLevel) {
      if (!riskLevel) return 'bg-gray-100 text-gray-800';
      if (riskLevel.includes('Thấp') || riskLevel.includes('Low')) return 'bg-green-100 text-green-800';
      if (riskLevel.includes('Trung bình') || riskLevel.includes('Medium')) return 'bg-yellow-100 text-yellow-800';
      if (riskLevel.includes('Cao') || riskLevel.includes('High')) return 'bg-red-100 text-red-800';
      return 'bg-gray-100 text-gray-800';
    }
    
    function getRiskLevelFromData(row) {
      const eventScore = +(row.event_score || 0);
      const riskOn = !!row.risk_on;
      const highVol = !!row.high_volatility;
      const close = +(row.close || 0);
      const trLowVal = trLow.value ? +trLow.value : null;
      const trHighVal = trHigh.value ? +trHigh.value : null;
      
      if (!trLowVal || !trHighVal) return 'Trung bình';
      
      // Tính vị trí trong Trading Range
      const width = Math.max(trHighVal - trLowVal, 1e-6);
      const pos = (close - trLowVal) / width;
      
      // Tín hiệu Wyckoff
      const hasSOS = +(row.sos_sow || 0) > 0.5;
      const hasSpring = +(row.spring_ut || 0) > 0.5;
      const hasSCBC = +(row.sc_bc || 0) > 0.5;
      const hasAR = +(row.ar || 0) > 0.5;
      const hasST = +(row.st || 0) > 0.5;
      
      // Volume analysis
      const volume = +(row.volume || 0);
      const volMA20 = +(row.vol_ma20 || 0);
      const volRatio = volMA20 > 0 ? volume / volMA20 : 1;
      
      // Risk assessment dựa trên Wyckoff principles
      
      // THẤP: Có tín hiệu rõ ràng và vị trí tốt
      if (
        (hasSOS && pos > 0.3 && pos < 0.7) ||  // SOS trong TR
        (hasSpring && pos < 0.3) ||             // Spring gần TR Low
        (hasAR && pos > 0.7) ||                 // AR gần TR High
        (eventScore > 1.5 && volRatio > 0.8 && volRatio < 1.5) // Event score cao với volume hợp lý
      ) {
        return 'Thấp';
      }
      
      // CAO: Vị trí nguy hiểm hoặc tín hiệu yếu
      if (
        (pos < 0.1 || pos > 0.9) ||             // Gần breakout
        (highVol && volRatio > 2.0) ||          // Volume quá cao
        (eventScore < 0.3 && !hasSOS && !hasSpring) || // Ít tín hiệu
        (pos > 0.8 && !hasAR && !hasSOS) ||     // Gần TR High nhưng không có tín hiệu
        (pos < 0.2 && !hasSpring && !hasSOS)    // Gần TR Low nhưng không có tín hiệu
      ) {
        return 'Cao';
      }
      
      // TRUNG BÌNH: Các trường hợp còn lại
      return 'Trung bình';
    }

    function analyzePhaseHistory(data) {
      const history = [];
      let currentPhase = null;
      let phaseStartDate = null;
      let phaseStartIndex = 0;
      
      // Phân tích từng ngày để xác định pha
      for (let i = 0; i < data.length; i++) {
        const row = data[i];
        const date = row.date;
        const close = +row.close;
        const trLowVal = trLow.value ? +trLow.value : null;
        const trHighVal = trHigh.value ? +trHigh.value : null;
        
        if (!trLowVal || !trHighVal) continue;
        
        // Tính toán pha dựa trên vị trí giá, tín hiệu và context
        const width = Math.max(trHighVal - trLowVal, 1e-6);
        const pos = (close - trLowVal) / width;
        const eventScore = +(row.event_score || 0);
        const volume = +(row.volume || 0);
        const volMA20 = +(row.vol_ma20 || 0);
        const volRatio = volMA20 > 0 ? volume / volMA20 : 1;
        
        // Tín hiệu mạnh
        const hasStrongSOS = row.sos_sow > 1.0;
        const hasStrongSpring = row.spring_ut > 1.0;
        const hasSCBC = row.sc_bc > 0.5;
        const hasAR = row.ar > 0.5;
        const hasST = row.st > 0.5;
        
        // Context từ 20 ngày gần đây
        const recentData = data.slice(Math.max(0, i - 20), i + 1);
        const avgEventScore = recentData.reduce((sum, r) => sum + +(r.event_score || 0), 0) / recentData.length;
        const avgVolRatio = recentData.reduce((sum, r) => {
          const vol = +(r.volume || 0);
          const volMA = +(r.vol_ma20 || 0);
          return sum + (volMA > 0 ? vol / volMA : 1);
        }, 0) / recentData.length;
        
        let phase;
        
        // Markup: Giá breakout trên TR High với SOS mạnh
        if (close > trHighVal && (hasStrongSOS || eventScore > 1.5)) {
          phase = 'Markup (Tăng giá)';
        }
        // Markdown: Giá breakout dưới TR Low với SOS mạnh
        else if (close < trLowVal && (hasStrongSOS || eventScore > 1.5)) {
          phase = 'Markdown (Giảm giá)';
        }
        // Accumulation: Gần TR Low với Spring và volume tích lũy
        else if (pos < 0.4 && (hasStrongSpring || hasSCBC) && avgVolRatio > 0.8) {
          phase = 'Accumulation (Tích lũy)';
        }
        // Distribution: Gần TR High với volume phân phối và không có momentum
        else if (pos > 0.6 && avgVolRatio > 1.2 && avgEventScore < 0.5) {
          phase = 'Distribution (Phân phối)';
        }
        // Trading Range: Trong TR với ít tín hiệu rõ ràng
        else if (pos >= 0.2 && pos <= 0.8 && avgEventScore < 1.0) {
          phase = 'Trading Range (Biên ngang)';
        }
        // Chuyển tiếp: Không rõ ràng hoặc có nhiều tín hiệu mâu thuẫn
        else {
          phase = 'Chuyển tiếp';
        }
        
        // Nếu pha thay đổi, lưu pha cũ và bắt đầu pha mới
        if (currentPhase && currentPhase !== phase) {
          const endRow = data[i-1];
          history.push({
            phase: currentPhase,
            startDate: phaseStartDate,
            endDate: data[i-1].date,
            duration: i - phaseStartIndex,
            startIndex: phaseStartIndex,
            endPrice: +endRow.close,
            endEventScore: +(endRow.event_score || 0),
            endRiskLevel: getRiskLevelFromData(endRow),
            trConfidence: trConf.value
          });
          currentPhase = phase;
          phaseStartDate = date;
          phaseStartIndex = i;
        } else if (!currentPhase) {
          currentPhase = phase;
          phaseStartDate = date;
          phaseStartIndex = i;
        }
      }
      
      // Thêm pha cuối cùng
      if (currentPhase) {
        const lastRow = data[data.length - 1];
        history.push({
          phase: currentPhase,
          startDate: phaseStartDate,
          endDate: data[data.length - 1].date,
          duration: data.length - phaseStartIndex,
          startIndex: phaseStartIndex,
          endPrice: +lastRow.close,
          endEventScore: +(lastRow.event_score || 0),
          endRiskLevel: getRiskLevelFromData(lastRow),
          trConfidence: trConf.value
        });
      }
      
      // Sắp xếp theo thời gian (mới nhất trước)
      return history.sort((a, b) => new Date(b.startDate) - new Date(a.startDate));
    }
    
    function analyzeRecentSignals(data) {
      const recent = data.slice(-60);
      const arr = [];
      
      function pushCol(col, name) { 
        recent.forEach(r => { 
          if (+r[col] > 0.5) {
            arr.push({ 
              date: r.date, 
              name, 
              score: +(r.event_score || 0),
              timestamp: new Date(r.date).getTime()
            }); 
          }
        }); 
      }
      
      pushCol('spring_ut', 'Spring/UT');
      pushCol('sos_sow', 'SOS/SOW');
      pushCol('st', 'ST');
      pushCol('sc_bc', 'SC/BC');
      
      // Sort theo ngày (mới nhất trước) và filter duplicates
      arr.sort((a,b) => b.timestamp - a.timestamp);
      
      // Remove duplicates based on date and name
      const uniqueSignals = [];
      const seen = new Set();
      arr.forEach(signal => {
        const key = `${signal.date}_${signal.name}`;
        if (!seen.has(key)) {
          seen.add(key);
          uniqueSignals.push(signal);
        }
      });
      
      return uniqueSignals;
    }
    
    function filterSignals() {
      let filtered = [...signals.value];
      
      if (showOnlyRecent.value) {
        const thirtyDaysAgo = new Date();
        thirtyDaysAgo.setDate(thirtyDaysAgo.getDate() - 30);
        const thirtyDaysAgoTimestamp = thirtyDaysAgo.getTime();
        
        filtered = filtered.filter(signal => signal.timestamp >= thirtyDaysAgoTimestamp);
      }
      
      filteredSignals.value = filtered;
    }

    function processVueContent(tempDiv) {
      const vueElements = tempDiv.querySelectorAll('[v-if], [v-for], [v-html]');
      vueElements.forEach(el => {
        // Xóa Vue directives
        el.removeAttribute('v-if');
        el.removeAttribute('v-for');
        el.removeAttribute('v-html');
      });
      
      // Thay thế Vue expressions với dữ liệu thực
      const textNodes = [];
      const walker = document.createTreeWalker(
        tempDiv,
        NodeFilter.SHOW_TEXT,
        null,
        false
      );
      
      let node;
      while (node = walker.nextNode()) {
        if (node.textContent.includes('{{') && node.textContent.includes('}}')) {
          textNodes.push(node);
        }
      }
      
      textNodes.forEach(textNode => {
        let text = textNode.textContent;
        
        // Thay thế các biến Vue với giá trị thực
        if (summary.value) {
          text = text.replace(/\{\{\s*symbol\s*\}\}/g, symbol.value);
          text = text.replace(/\{\{\s*lastCloseFmt\s*\}\}/g, lastCloseFmt.value);
          text = text.replace(/\{\{\s*lastEventScoreFmt\s*\}\}/g, lastEventScoreFmt.value);
          text = text.replace(/\{\{\s*trLow\s*==\s*null\s*\?\s*'—'\s*:\s*\(trLow\s*\/\s*1000\)\.toFixed\(2\)\s*\}\}/g, 
            trLow.value == null ? '—' : (trLow.value / 1000).toFixed(2));
          text = text.replace(/\{\{\s*trHigh\s*==\s*null\s*\?\s*'—'\s*:\s*\(trHigh\s*\/\s*1000\)\.toFixed\(2\)\s*\}\}/g, 
            trHigh.value == null ? '—' : (trHigh.value / 1000).toFixed(2));
          text = text.replace(/\{\{\s*trConf\.toFixed\(2\)\s*\}\}/g, trConf.value.toFixed(2));
          text = text.replace(/\{\{\s*phaseVi\s*\}\}/g, phaseVi.value);
          text = text.replace(/\{\{\s*bias\s*\}\}/g, bias.value);
        }
        
        if (recommendations.value) {
          text = text.replace(/\{\{\s*recommendations\.wyckoff_phase\s*\}\}/g, recommendations.value.wyckoff_phase);
          text = text.replace(/\{\{\s*\(recommendations\.position_in_tr\s*\*\s*100\)\.toFixed\(1\)\s*\}\}/g, 
            (recommendations.value.position_in_tr * 100).toFixed(1));
          text = text.replace(/\{\{\s*recommendations\.risk_level\s*\}\}/g, recommendations.value.risk_level);
        }
        
        textNode.textContent = text;
      });
      
      // Xử lý recommendations section
      const recommendationsDiv = tempDiv.querySelector('.card[v-if="recommendations"]');
      if (recommendationsDiv && recommendations.value) {
        recommendationsDiv.removeAttribute('v-if');
        
        // Thay thế v-for loops
        const recommendationItems = recommendationsDiv.querySelectorAll('[v-for*="recommendations.recommendations"]');
        recommendationItems.forEach(item => {
          const parent = item.parentNode;
          const template = item.outerHTML;
          item.remove();
          
          recommendations.value.recommendations.forEach(rec => {
            const newItem = document.createElement('li');
            newItem.textContent = rec;
            parent.appendChild(newItem);
          });
        });
        
        const nextStepsItems = recommendationsDiv.querySelectorAll('[v-for*="recommendations.next_steps"]');
        nextStepsItems.forEach(item => {
          const parent = item.parentNode;
          const template = item.outerHTML;
          item.remove();
          
          recommendations.value.next_steps.forEach(step => {
            const newItem = document.createElement('li');
            newItem.textContent = step;
            parent.appendChild(newItem);
          });
        });
      }
      
      // Xử lý signals table
      const signalsRows = tempDiv.querySelectorAll('[v-for*="signals"]');
      signalsRows.forEach(row => {
        const parent = row.parentNode;
        const template = row.outerHTML;
        row.remove();
        
        signals.value.slice(0, 10).forEach(signal => {
          const newRow = document.createElement('tr');
          newRow.innerHTML = `
            <td>${signal.date}</td>
            <td>${signal.name}</td>
            <td>${signal.score.toFixed(2)}</td>
          `;
          parent.appendChild(newRow);
        });
      });
    }

    const bias = computed(() => {
      if (trLow.value != null && lastClose.value != null && lastClose.value < trLow.value) return 'Bearish';
      if (riskOn.value && trHigh.value != null && lastClose.value != null && lastClose.value >= trHigh.value) return 'Bullish';
      return 'Neutral';
    });
    const badgeClass = computed(() => bias.value === 'Bullish' ? 'bull' : (bias.value === 'Bearish' ? 'bear' : 'neutral'));
    const lastCloseFmt = computed(() => fmt(lastClose.value ? lastClose.value / 1000 : null));
    const lastEventScoreFmt = computed(() => fmt(lastEventScore.value));

    const phaseVi = computed(() => {
      // Sử dụng cùng logic với wyckoffPhase để đảm bảo nhất quán
      const phase = wyckoffPhase.value;
      if (phase === 'Accumulation (Tích lũy)') return 'Tích lũy';
      if (phase === 'Distribution (Phân phối)') return 'Phân phối';
      if (phase === 'Markup (Tăng giá)') return 'Tăng giá';
      if (phase === 'Markdown (Giảm giá)') return 'Giảm giá';
      if (phase === 'Trading Range (Biên ngang)') return 'Trong biên TR';
      return 'Chuyển tiếp';
    });

    const wyckoffPhase = computed(() => {
      // Ưu tiên sử dụng dữ liệu từ recommendations nếu có
      if (recommendations.value && recommendations.value.wyckoff_phase) {
        return recommendations.value.wyckoff_phase;
      }
      
      // Fallback logic nếu không có recommendations
      if (trLow.value == null || trHigh.value == null || lastClose.value == null) return 'Chưa xác định';
      const width = Math.max(trHigh.value - trLow.value, 1e-6);
      const pos = (lastClose.value - trLow.value) / width;
      const hasRecentSOS = signals.value.some(s => s.name === 'SOS/SOW' && s.score > 1.0);
      const hasRecentSpring = signals.value.some(s => s.name === 'Spring/UT' && s.score > 1.0);
      
      if (lastClose.value > trHigh.value && hasRecentSOS) return 'Markup (Tăng giá)';
      if (lastClose.value < trLow.value && hasRecentSOS) return 'Markdown (Giảm giá)';
      if (pos < 0.3 && hasRecentSpring) return 'Accumulation (Tích lũy)';
      if (pos > 0.7 && !riskOn.value) return 'Distribution (Phân phối)';
      if (pos >= 0.3 && pos <= 0.7) return 'Trading Range (Biên ngang)';
      return 'Chuyển tiếp';
    });

    const conclusionTitle = computed(() => {
      const phase = wyckoffPhase.value;
      if (phase === 'Markup (Tăng giá)') return 'Pha Markup: Ưu tiên theo dõi điểm vào theo xu hướng tăng';
      if (phase === 'Markdown (Giảm giá)') return 'Pha Markdown: Ưu tiên phòng thủ và tránh mua đuổi';
      if (phase === 'Accumulation (Tích lũy)') return 'Pha Accumulation: Chờ cơ hội mua sớm với Spring/Test';
      if (phase === 'Distribution (Phân phối)') return 'Pha Distribution: Cảnh giác và chuẩn bị bán/hedge';
      if (phase === 'Trading Range (Biên ngang)') return 'Pha Trading Range: Chờ breakout hoặc Spring/UT';
      return 'Pha chuyển tiếp: Chờ tín hiệu xác nhận';
    });
    const conclusionItems = computed(() => {
      const items = [];
      const phase = wyckoffPhase.value;
      
      // Thêm thông tin pha Wyckoff
      items.push(`<b>Pha Wyckoff hiện tại: ${phase}</b>`);
      
      if (phase === 'Markup (Tăng giá)') {
        items.push('Xu hướng tăng đã được xác lập sau SOS breakout. Ưu tiên mua tại BU/LPS.');
        items.push('Theo dõi continuation patterns: spread rộng, close gần high, volume ủng hộ.');
      } else if (phase === 'Markdown (Giảm giá)') {
        items.push('Xu hướng giảm đã được xác lập sau SOW breakdown. Tránh mua, xem xét bán/hedge.');
        items.push('Chờ Spring + Test thành công để cân nhắc mua lại.');
      } else if (phase === 'Accumulation (Tích lũy)') {
        items.push('Smart money đang tích lũy. Ưu tiên mua tại Spring + Test thành công.');
        items.push('Theo dõi SOS breakout qua TR High để xác nhận chuyển sang Markup.');
      } else if (phase === 'Distribution (Phân phối)') {
        items.push('Smart money đang phân phối. Cảnh giác Upthrust/UTAD gần TR High.');
        items.push('Chuẩn bị cho SOW breakdown và chuyển sang Markdown.');
      } else if (phase === 'Trading Range (Biên ngang)') {
        items.push('Giá trong biên TR, chờ breakout hoặc Spring/UT để xác định hướng.');
        items.push('Ưu tiên chờ: Spring + Test tại TR Low hoặc SOS qua TR High.');
      } else {
        items.push('Pha chuyển tiếp, cần thêm tín hiệu để xác định rõ hướng.');
      }
      
      const top = signals.value[0];
      if (top) items.push(`Tín hiệu gần đây nổi bật: ${top.name} ngày ${top.date} (score ${top.score.toFixed(2)}).`);
      return items;
    });

    const nextSteps = computed(() => {
      const steps = [];
      if (bias.value === 'Bullish') {
        steps.push('Đặt cảnh báo giá tại TR High và trên đỉnh gần nhất (+0.5-1%).');
        steps.push('Chuẩn bị kế hoạch vào tại BU/LPS: xác nhận nến tăng với vol giảm so với SOS.');
        steps.push('Quy mô vị thế <= 0.5-1% rủi ro; dừng lỗ dưới TR High hoặc dưới đáy BU/LPS.');
      } else if (bias.value === 'Bearish') {
        steps.push('Đặt cảnh báo tại TR Low và đáy gần nhất (-0.5-1%).');
        steps.push('Xem xét bảo vệ danh mục: giảm tỷ trọng khi hồi yếu/Upthrust gần TR High.');
        steps.push('Tránh mở vị thế mua mới cho tới khi có reclaim đáng tin (Spring + Test).');
      } else {
        steps.push('Theo dõi hai kịch bản: (1) Spring + Test tại TR Low, (2) SOS qua TR High.');
        steps.push('Chuẩn bị checklist xác nhận: spread rộng, close gần cực, volume ủng hộ, risk-on.');
        steps.push('Ghi nhật ký các sự kiện có điểm event_score cao để tái đánh giá hàng ngày.');
      }
      if (highVol.value) steps.push('Volatility cao: giảm quy mô lệnh và nới dừng hợp lý, ưu tiên điểm vào rõ ràng.');
      if (!riskOn.value) steps.push('Risk-Off: cân nhắc hạ rủi ro tổng thể, yêu cầu tín hiệu mạnh hơn mới vào lệnh.');
      return steps;
    });

    const canExportPDF = computed(() => {
      return summary.value && df.value.length > 0;
    });
    
    const displayedPhaseHistory = computed(() => {
      if (showAllPhases.value) {
        return phaseHistory.value;
      } else {
        return phaseHistory.value.slice(0, 5);
      }
    });

    function plot() {
      if (!df.value.length) return;
      const rows = df.value.slice(-300);
      const x = rows.map(r => r.date);
      const open = rows.map(r => +r.open / 1000);
      const high = rows.map(r => +r.high / 1000);
      const low = rows.map(r => +r.low / 1000);
      const close = rows.map(r => +r.close / 1000);
      const volume = rows.map(r => +r.volume);
      const sma200 = rows.map(r => r.sma200 ? +r.sma200 / 1000 : null);

      const traces = [];
      traces.push({
        type: 'candlestick', x, open, high, low, close, name: 'Giá',
        increasing: { line: { color: '#26a69a' } }, decreasing: { line: { color: '#ef5350' } },
        hovertemplate: '<b>%{x}</b><br>Open: %{open:.2f}<br>High: %{high:.2f}<br>Low: %{low:.2f}<br>Close: %{close:.2f}<extra></extra>'
      });
      traces.push({ type: 'scatter', mode: 'lines', x, y: sma200, name: 'SMA200', line: { color: '#ff9800', width: 1.2 }, hovertemplate: 'SMA200: %{y:.2f}<extra></extra>', yaxis: 'y' });
      traces.push({ type: 'bar', x, y: volume, name: 'Volume', marker: { color: rows.map(r => (+r.close >= +r.open) ? '#26a69a' : '#ef5350') }, yaxis: 'y2', hovertemplate: '%{x}<br>Volume: %{y:,}<extra></extra>' });

      function addEvent(col, name, color) {
        const sel = rows.filter(r => +r[col] > 0.5);
        if (!sel.length) return;
        traces.push({
          type: 'scatter', mode: 'markers', x: sel.map(r => r.date), y: sel.map(r => +r.close / 1000),
          name, marker: { color, size: 7 },
          customdata: sel.map(r => +r.event_score || 0),
          hovertemplate: `<b>${name}</b><br>%{x}<br>Close: %{y:.2f}<br>Event score: %{customdata:.2f}<extra></extra>`
        });
      }
      addEvent('sc_bc', 'SC/BC', '#d81b60');
      addEvent('st', 'ST', '#00897b');
      addEvent('spring_ut', 'Spring/UT', '#7e57c2');
      addEvent('sos_sow', 'SOS/SOW', '#1e88e5');

      const shapes = [];
      if (trLow.value != null) shapes.push({ type: 'line', xref: 'paper', x0: 0, x1: 1, yref: 'y', y0: trLow.value / 1000, y1: trLow.value / 1000, line: { color: '#ab47bc', dash: 'dash' } });
      if (trHigh.value != null) shapes.push({ type: 'line', xref: 'paper', x0: 0, x1: 1, yref: 'y', y0: trHigh.value / 1000, y1: trHigh.value / 1000, line: { color: '#5c6bc0', dash: 'dash' } });

      Plotly.newPlot('chart', traces, {
        template: 'plotly_white',
        hovermode: 'x unified',
        legend: { orientation: 'h', yanchor: 'bottom', y: 1.02, xanchor: 'right', x: 1 },
        grid: { rows: 2, columns: 1, roworder: 'top to bottom' },
        yaxis: { title: 'Giá', domain: [0.35, 1] },
        yaxis2: { title: 'Volume', domain: [0, 0.28] },
        xaxis: { rangeslider: { visible: false } },
        shapes
      }, { responsive: true });
    }

    async function loadAvailableSymbols() {
      try {
        const response = await fetch('/output/');
        const html = await response.text();
        const parser = new DOMParser();
        const doc = parser.parseFromString(html, 'text/html');
        const links = Array.from(doc.querySelectorAll('a[href]'))
          .map(a => a.getAttribute('href'))
          .filter(href => href && href.endsWith('/') && href !== '../')
          .map(href => href.replace('/', ''));
        availableSymbols.value = links;
        console.log('Available symbols:', links);
      } catch (err) {
        console.warn('Could not load available symbols:', err);
        availableSymbols.value = ['DIG', 'PDR']; // fallback
      }
    }

    function loadData() {
      // Clear previous timeout
      if (loadTimeout) {
        clearTimeout(loadTimeout);
      }
      
      // Debounce loading to prevent too many requests
      loadTimeout = setTimeout(() => {
        doLoadData();
      }, 300);
    }
    
    function doLoadData() {
      // Use site-root absolute path so requests work from /src/vue_report/
      const base = '/output';
      symbol.value = (symbol.value || '').trim().toUpperCase();
      
      // Don't load if symbol is empty
      if (!symbol.value) {
        return;
      }
      
      Promise.all([
        fetch(`${base}/${symbol.value}/${symbol.value}_summary.json`).then(r => r.json()),
        fetch(`${base}/${symbol.value}/${symbol.value}_recommendations.json`).then(r => r.json()),
        new Promise((resolve, reject) => {
          Papa.parse(`${base}/${symbol.value}/${symbol.value}_analysis.csv`, {
            download: true,
            header: true,
            dynamicTyping: true,
            complete: (res) => resolve(res.data),
            error: reject
          });
        })
      ]).then(([summaryData, recommendationsData, rows]) => {
        summary.value = summaryData;
        recommendations.value = recommendationsData;
        trLow.value = summaryData.tr_low ?? null;
        trHigh.value = summaryData.tr_high ?? null;
        trConf.value = summaryData.tr_confidence ?? 0;
        
        df.value = rows.filter(r => r.date && r.close);
        if (df.value.length) {
          const last = df.value[df.value.length - 1];
          lastClose.value = +last.close;
          lastEventScore.value = +(last.event_score || 0);
          riskOn.value = !!last.risk_on;
          highVol.value = !!last.high_volatility;
        }
        
        // Phân tích tín hiệu gần đây
        signals.value = analyzeRecentSignals(df.value);
        
        // Phân tích lịch sử pha
        phaseHistory.value = analyzePhaseHistory(df.value);
        
        filterSignals();
        plot();
      }).catch(err => {
        console.error('Load error', err);
        alert('Không tải được dữ liệu. Hãy chắc chắn đã tạo output CSV/JSON trước.');
      });
    }

    function exportPDF(event) {
      // Kiểm tra dữ liệu đầy đủ
      if (!summary.value || !recommendations.value || df.value.length === 0) {
        alert('Vui lòng đợi dữ liệu tải xong trước khi xuất PDF');
        return;
      }
      
      // Lưu reference đến button
      const button = event.target;
      const originalText = button.textContent;
      button.textContent = 'Đang tạo PDF...';
      button.disabled = true;
      
      try {
        // Kiểm tra chart đã render chưa
        const chartDiv = document.getElementById('chart');
        if (!chartDiv || chartDiv.children.length === 0) {
          alert('Biểu đồ chưa sẵn sàng. Vui lòng đợi thêm vài giây rồi thử lại.');
          button.textContent = originalText;
          button.disabled = false;
          return;
        }
        
        // Capture chart as image first
        Plotly.toImage('chart', {format: 'png', width: 1200, height: 800}).then(function(dataUrl) {
          // Import PDF generator
          import('./pdf_generator.js').then(({ generatePDFContent, printPDF }) => {
            // Tạo HTML content hoàn chỉnh cho PDF với chart
            const pdfContent = generatePDFContent(
              symbol.value,
              summary.value,
              recommendations.value,
              df.value,
              signals.value,
              conclusionTitle.value,
              conclusionItems.value,
              nextSteps.value,
              lastCloseFmt.value,
              lastEventScoreFmt.value,
              riskOn.value,
              highVol.value,
              phaseVi.value,
              trLow.value,
              trHigh.value,
              trConf.value,
              dataUrl // Thêm chart image
            );
            
            // Print PDF
            printPDF(pdfContent);
            
            // Restore button
            button.textContent = originalText;
            button.disabled = false;
          }).catch(error => {
            console.error('PDF generation error:', error);
            alert('Lỗi khi tạo PDF. Vui lòng thử lại.');
            button.textContent = originalText;
            button.disabled = false;
          });
        }).catch(function(err) {
          console.error('Error capturing chart:', err);
          alert('Lỗi khi capture biểu đồ. Vui lòng thử lại.');
          button.textContent = originalText;
          button.disabled = false;
        });
        
      } catch (error) {
        console.error('PDF generation error:', error);
        alert('Lỗi khi tạo PDF. Vui lòng thử lại.');
        button.textContent = originalText;
        button.disabled = false;
      }
    }

    // Navigation functions
    function goToDashboard() {
      window.location.href = 'dashboard.html';
    }

    function previousStock() {
      const currentIndex = availableSymbols.value.indexOf(symbol.value);
      if (currentIndex > 0) {
        symbol.value = availableSymbols.value[currentIndex - 1];
        loadData();
      }
    }

    function nextStock() {
      const currentIndex = availableSymbols.value.indexOf(symbol.value);
      if (currentIndex < availableSymbols.value.length - 1) {
        symbol.value = availableSymbols.value[currentIndex + 1];
        loadData();
      }
    }

    const hasPrevious = computed(() => {
      const currentIndex = availableSymbols.value.indexOf(symbol.value);
      return currentIndex > 0;
    });

    const hasNext = computed(() => {
      const currentIndex = availableSymbols.value.indexOf(symbol.value);
      return currentIndex < availableSymbols.value.length - 1;
    });

    // Handle URL parameters
    function getUrlParameter(name) {
      const urlParams = new URLSearchParams(window.location.search);
      return urlParams.get(name);
    }

    onMounted(async () => {
      await loadAvailableSymbols();
      
      // Check for symbol in URL parameter after symbols are loaded
      const urlSymbol = getUrlParameter('symbol');
      if (urlSymbol && availableSymbols.value.includes(urlSymbol)) {
        symbol.value = urlSymbol;
        loadData(); // Load data for the URL symbol
      } else if (availableSymbols.value.length > 0) {
        // Set default symbol if no URL parameter
        symbol.value = availableSymbols.value[0];
        loadData();
      }
    });

    return { 
      symbol, summary, df, recommendations, loadData, loadAvailableSymbols, exportPDF, bias, badgeClass, 
      lastCloseFmt, lastEventScoreFmt, riskOn, highVol, trLow, trHigh, trConf, 
      phaseVi, signals, filteredSignals, showOnlyRecent, filterSignals, formatDate, 
      conclusionTitle, conclusionItems, nextSteps, canExportPDF, availableSymbols,
      goToDashboard, previousStock, nextStock, hasPrevious, hasNext,
      phaseHistory, displayedPhaseHistory, showAllPhases, getPhaseColor, getPhaseColorForHistory, getRiskColor, lastClose, lastEventScore, fmt
    };
  }
}).mount('#app');
