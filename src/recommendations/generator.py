"""
Recommendations generator for Wyckoff analysis results.

This module provides comprehensive Wyckoff methodology analysis including:
- Phase detection (Accumulation, Distribution, Markup, Markdown)
- Event scoring (SC/BC, AR, ST, Spring/UT, SOS/SOW, LPS, BU)
- Risk assessment with R/R ratio
- Market correlation analysis (VN-Index)
- Phase transition validation
"""

from __future__ import annotations

import logging
import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def validate_recommendations_output(recommendations: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and ensure output schema consistency."""
    required_fields = [
        "symbol", "current_price", "trading_range", "position_in_tr", 
        "wyckoff_phase", "market_regime", "recent_signals", 
        "recommendations", "next_steps", "risk_level"
    ]
    
    # Ensure all required fields exist
    for field in required_fields:
        if field not in recommendations:
            recommendations[field] = None
    
    # Ensure recommendations is a list of dicts with required fields
    if isinstance(recommendations.get("recommendations"), list):
        for rec in recommendations["recommendations"]:
            if isinstance(rec, dict):
                if "text" not in rec:
                    rec["text"] = str(rec)
                if "confidence" not in rec:
                    rec["confidence"] = 0.5
                if "priority" not in rec:
                    rec["priority"] = "medium"
    
    return recommendations


# ============================================================================
# PHASE 1A: FOUNDATION LAYER - Basic Helper Functions
# ============================================================================

def calculate_price_momentum(df: pd.DataFrame, window: int = 10) -> float:
    """
    Calculate price momentum using linear regression slope.
    
    Momentum indicates the strength and direction of price trend.
    Positive momentum suggests uptrend, negative suggests downtrend.
    
    Args:
        df: DataFrame with 'close' column
        window: Number of periods to calculate momentum (default: 10)
        
    Returns:
        float: Momentum value (slope of linear regression)
               Returns 0.0 if insufficient data or calculation fails
               
    Example:
        >>> momentum = calculate_price_momentum(df, window=10)
        >>> if momentum > 0:
        >>>     print("Uptrend detected")
    """
    try:
        recent = df.tail(window)
        if len(recent) < 3:
            logger.debug(f"Insufficient data for momentum calculation: {len(recent)} rows (need >= 3)")
            return 0.0
        
        x = np.arange(len(recent))
        y = recent['close'].values
        
        # Check for invalid values
        if np.any(np.isnan(y)) or np.any(np.isinf(y)):
            logger.warning("Invalid values (NaN/Inf) in price data for momentum calculation")
            return 0.0
        
        # Calculate linear regression slope
        slope, _ = np.polyfit(x, y, 1)
        return float(slope)
    
    except Exception as e:
        logger.error(f"Error calculating price momentum: {e}")
        return 0.0  # Safe default


def calculate_effort_vs_result(df: pd.DataFrame, window: int = 5) -> float:
    """
    Calculate Effort vs Result (EVR) ratio - a key Wyckoff concept.
    
    EVR compares volume (effort) to price spread (result):
    - High EVR (>1.5): High effort, low result → Accumulation/Distribution
    - Low EVR (<0.8): Low effort, high result → Markup continuation
    - Normal EVR (0.8-1.5): Balanced market
    
    Args:
        df: DataFrame with 'volume', 'spread', and optionally 'atr' columns
        window: Number of periods to analyze (default: 5)
        
    Returns:
        float: EVR ratio (effort / result)
               Returns 1.0 if calculation fails (neutral value)
               
    Example:
        >>> evr = calculate_effort_vs_result(df)
        >>> if evr > 1.5:
        >>>     print("High effort, low result - potential accumulation")
    """
    try:
        recent = df.tail(window)
        if len(recent) < 2:
            logger.debug(f"Insufficient data for EVR: {len(recent)} rows (need >= 2)")
            return 1.0
        
        # Calculate effort (volume relative to average)
        vol_avg = df['volume'].tail(50).mean()
        if vol_avg == 0 or np.isnan(vol_avg):
            logger.debug("Invalid volume average for EVR calculation")
            return 1.0
        
        effort = recent['volume'].mean() / vol_avg
        
        # Calculate result (spread relative to ATR or average)
        if 'atr' in df.columns:
            atr_avg = df['atr'].tail(50).mean()
        else:
            atr_avg = recent['spread'].mean() if 'spread' in recent.columns else 1.0
        
        if atr_avg == 0 or np.isnan(atr_avg):
            logger.debug("Invalid ATR/spread average for EVR calculation")
            return 1.0
        
        result = recent['spread'].mean() / atr_avg if 'spread' in recent.columns else 1.0
        
        # Avoid division by zero
        if result == 0:
            return 1.0
        
        evr = effort / result
        
        # Sanity check
        if np.isnan(evr) or np.isinf(evr):
            logger.warning("EVR calculation resulted in NaN/Inf")
            return 1.0
        
        return float(evr)
    
    except Exception as e:
        logger.error(f"Error calculating EVR: {e}")
        return 1.0  # Safe default


def detect_volume_climax(df: pd.DataFrame, window: int = 50) -> bool:
    """
    Detect Volume Climax - abnormally high volume spike.
    
    Volume Climax indicates:
    - Selling Climax (SC): Panic selling at bottom
    - Buying Climax (BC): Euphoric buying at top
    
    Threshold: Volume > 2.5x average
    
    Args:
        df: DataFrame with 'volume' column
        window: Number of periods for average calculation (default: 50)
        
    Returns:
        bool: True if volume climax detected, False otherwise
        
    Example:
        >>> if detect_volume_climax(df):
        >>>     print("Volume Climax detected - potential reversal point")
    """
    try:
        if len(df) < window:
            return False
        
        latest_vol = df['volume'].iloc[-1]
        avg_vol = df['volume'].tail(window).mean()
        
        if avg_vol == 0 or np.isnan(avg_vol) or np.isnan(latest_vol):
            return False
        
        is_climax = latest_vol > avg_vol * 2.5
        
        if is_climax:
            logger.info(f"Volume Climax detected: {latest_vol:.0f} vs avg {avg_vol:.0f} ({latest_vol/avg_vol:.1f}x)")
        
        return is_climax
    
    except Exception as e:
        logger.error(f"Error detecting volume climax: {e}")
        return False


def detect_volume_dryup(df: pd.DataFrame, window: int = 20) -> bool:
    """
    Detect Volume Dry-up - abnormally low volume.
    
    Volume Dry-up indicates:
    - In Trading Range: Preparation for breakout
    - After Climax: Smart money accumulation
    
    Threshold: Volume < 60% of average
    
    Args:
        df: DataFrame with 'volume' column
        window: Number of periods for average calculation (default: 20)
        
    Returns:
        bool: True if volume dry-up detected, False otherwise
        
    Example:
        >>> if detect_volume_dryup(df):
        >>>     print("Volume Dry-up detected - watch for breakout")
    """
    try:
        if len(df) < window:
            return False
        
        recent_vol = df['volume'].tail(5).mean()
        avg_vol = df['volume'].tail(window).mean()
        
        if avg_vol == 0 or np.isnan(avg_vol) or np.isnan(recent_vol):
            return False
        
        is_dryup = recent_vol < avg_vol * 0.6
        
        if is_dryup:
            logger.info(f"Volume Dry-up detected: {recent_vol:.0f} vs avg {avg_vol:.0f} ({recent_vol/avg_vol:.1%})")
        
        return is_dryup
    
    except Exception as e:
        logger.error(f"Error detecting volume dry-up: {e}")
        return False


def analyze_volume_pattern(df: pd.DataFrame, window: int = 20) -> Dict[str, Any]:
    """
    Comprehensive volume pattern analysis.
    
    Analyzes:
    - Volume trend (increasing/decreasing/stable)
    - Volume bias (bullish/bearish/neutral)
    - Volume climax presence
    - Volume dry-up presence
    
    Args:
        df: DataFrame with 'volume', 'open', 'close' columns
        window: Number of periods to analyze (default: 20)
        
    Returns:
        Dict containing:
            - trend: 'increasing', 'decreasing', or 'stable'
            - bias: 'bullish', 'bearish', or 'neutral'
            - ratio: Volume ratio (up days / down days)
            - has_climax: Boolean indicating volume climax
            - has_dryup: Boolean indicating volume dry-up
            
    Example:
        >>> vol_pattern = analyze_volume_pattern(df)
        >>> if vol_pattern['bias'] == 'bullish' and vol_pattern['has_dryup']:
        >>>     print("Bullish accumulation pattern")
    """
    try:
        recent = df.tail(window)
        
        # Volume trend analysis
        vol_ma_short = recent['volume'].tail(5).mean()
        vol_ma_long = recent['volume'].mean()
        
        if vol_ma_short > vol_ma_long * 1.1:
            vol_trend = 'increasing'
        elif vol_ma_short < vol_ma_long * 0.9:
            vol_trend = 'decreasing'
        else:
            vol_trend = 'stable'
        
        # Volume bias analysis (up days vs down days)
        up_days = recent[recent['close'] > recent['open']]
        down_days = recent[recent['close'] < recent['open']]
        
        vol_up = up_days['volume'].mean() if len(up_days) > 0 else 0
        vol_down = down_days['volume'].mean() if len(down_days) > 0 else 0
        
        if vol_up > vol_down * 1.2:
            vol_bias = 'bullish'
        elif vol_down > vol_up * 1.2:
            vol_bias = 'bearish'
        else:
            vol_bias = 'neutral'
        
        return {
            'trend': vol_trend,
            'bias': vol_bias,
            'ratio': vol_up / vol_down if vol_down > 0 else 1.0,
            'has_climax': detect_volume_climax(df),
            'has_dryup': detect_volume_dryup(df)
        }
    
    except Exception as e:
        logger.error(f"Error analyzing volume pattern: {e}")
        return {
            'trend': 'stable',
            'bias': 'neutral',
            'ratio': 1.0,
            'has_climax': False,
            'has_dryup': False
        }


def generate_recommendations(df: pd.DataFrame, summary: Dict[str, Any], symbol: str) -> Dict[str, Any]:
    """
    Generate trading recommendations based on Wyckoff analysis.
    
    Args:
        df: Analysis dataframe with features and event scores
        summary: Summary statistics
        symbol: Stock symbol
        
    Returns:
        Dictionary containing recommendations and analysis
    """
    if df.empty:
        return {"error": "No data available"}
    
    # Get latest data
    latest = df.iloc[-1]
    tr_low = summary.get('tr_low', 0)
    tr_high = summary.get('tr_high', 0)
    tr_confidence = summary.get('tr_confidence', 0)
    
    # Calculate current position in TR
    current_price = latest['close']
    tr_width = max(tr_high - tr_low, 1e-6)
    position_in_tr = (current_price - tr_low) / tr_width
    
    # Determine Wyckoff phase
    wyckoff_phase = determine_wyckoff_phase(df, summary, latest)
    
    # Generate signals analysis
    recent_signals = analyze_recent_signals(df)
    
    # Generate recommendations
    recommendations = {
        "symbol": symbol,
        "current_price": float(current_price),
        "trading_range": {
            "low": float(tr_low),
            "high": float(tr_high),
            "confidence": float(tr_confidence)
        },
        "position_in_tr": float(position_in_tr),
        "wyckoff_phase": wyckoff_phase,
        "market_regime": {
            "risk_on": bool(latest.get('risk_on', False)),
            "high_volatility": bool(latest.get('high_volatility', False))
        },
        "recent_signals": recent_signals,
        "recommendations": generate_phase_recommendations(wyckoff_phase, position_in_tr, recent_signals),
        "next_steps": generate_next_steps(wyckoff_phase, position_in_tr, recent_signals),
        "risk_level": assess_risk_level(wyckoff_phase, tr_confidence, latest.get('event_score', 0))
    }
    
    # Validate output schema
    recommendations = validate_recommendations_output(recommendations)
    
    return recommendations


def determine_wyckoff_phase(df: pd.DataFrame, summary: Dict[str, Any], latest: pd.Series) -> str:
    """Determine current Wyckoff phase."""
    tr_low = summary.get('tr_low', 0)
    tr_high = summary.get('tr_high', 0)
    current_price = latest['close']
    
    if tr_low == 0 or tr_high == 0:
        return "Chưa xác định"
    
    # Check recent signals
    recent_df = df.tail(20)
    has_recent_sos = recent_df['sos_sow'].max() > 0.5
    has_recent_spring = recent_df['spring_ut'].max() > 0.5
    
    # Determine phase based on price position and signals
    if current_price > tr_high and has_recent_sos:
        return "Markup (Tăng giá)"
    elif current_price < tr_low and has_recent_sos:
        return "Markdown (Giảm giá)"
    elif (current_price - tr_low) / (tr_high - tr_low) < 0.3 and has_recent_spring:
        return "Accumulation (Tích lũy)"
    elif (current_price - tr_low) / (tr_high - tr_low) > 0.7 and not latest.get('risk_on', True):
        return "Distribution (Phân phối)"
    elif 0.3 <= (current_price - tr_low) / (tr_high - tr_low) <= 0.7:
        return "Trading Range (Biên ngang)"
    else:
        return "Chuyển tiếp"


def analyze_recent_signals(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Analyze recent Wyckoff signals."""
    recent_df = df.tail(60)
    signals = []
    
    # Get date column name (could be 'date' or index)
    date_col = 'date' if 'date' in df.columns else df.index.name or 'index'
    
    for idx, row in recent_df.iterrows():
        date_val = str(row[date_col]) if date_col in row else str(idx)
        
        if row.get('spring_ut', 0) > 0.5:
            signals.append({
                "date": date_val,
                "type": "Spring/UT",
                "score": float(row.get('event_score', 0)),
                "description": "Spring hoặc Upthrust pattern"
            })
        if row.get('sos_sow', 0) > 0.5:
            signals.append({
                "date": date_val,
                "type": "SOS/SOW",
                "score": float(row.get('event_score', 0)),
                "description": "Sign of Strength hoặc Sign of Weakness"
            })
        if row.get('st', 0) > 0.5:
            signals.append({
                "date": date_val,
                "type": "ST",
                "score": float(row.get('event_score', 0)),
                "description": "Secondary Test"
            })
        if row.get('sc_bc', 0) > 0.5:
            signals.append({
                "date": date_val,
                "type": "SC/BC",
                "score": float(row.get('event_score', 0)),
                "description": "Selling Climax hoặc Buying Climax"
            })
    
    # Sort by score and return top 10
    signals.sort(key=lambda x: x['score'], reverse=True)
    return signals[:10]


def generate_phase_recommendations(phase: str, position_in_tr: float, recent_signals: List[Dict]) -> List[Dict[str, Any]]:
    """Generate recommendations based on Wyckoff phase with confidence scores."""
    
    # Template-based recommendations with confidence scores
    phase_templates = {
        "Markup (Tăng giá)": [
            {"text": "Xu hướng tăng đã được xác lập sau SOS breakout", "confidence": 0.9, "priority": "high"},
            {"text": "Ưu tiên mua tại BU/LPS (Back-up/Last Point of Support)", "confidence": 0.8, "priority": "high"},
            {"text": "Theo dõi continuation patterns: spread rộng, close gần high, volume ủng hộ", "confidence": 0.7, "priority": "medium"},
            {"text": "Stop loss dưới TR Low hoặc LPS gần nhất", "confidence": 0.9, "priority": "high"}
        ],
        "Markdown (Giảm giá)": [
            {"text": "Xu hướng giảm đã được xác lập sau SOW breakdown", "confidence": 0.9, "priority": "high"},
            {"text": "Tránh mua, xem xét bán/hedge", "confidence": 0.8, "priority": "high"},
            {"text": "Chờ Spring + Test thành công để cân nhắc mua lại", "confidence": 0.7, "priority": "medium"},
            {"text": "Stop loss trên TR High hoặc resistance gần nhất", "confidence": 0.9, "priority": "high"}
        ],
        "Accumulation (Tích lũy)": [
            {"text": "Smart money đang tích lũy", "confidence": 0.8, "priority": "high"},
            {"text": "Ưu tiên mua tại Spring + Test thành công", "confidence": 0.8, "priority": "high"},
            {"text": "Theo dõi SOS breakout qua TR High để xác nhận chuyển sang Markup", "confidence": 0.7, "priority": "medium"},
            {"text": "Stop loss dưới Spring low", "confidence": 0.9, "priority": "high"}
        ],
        "Distribution (Phân phối)": [
            {"text": "Smart money đang phân phối", "confidence": 0.8, "priority": "high"},
            {"text": "Cảnh giác Upthrust/UTAD gần TR High", "confidence": 0.7, "priority": "medium"},
            {"text": "Chuẩn bị cho SOW breakdown và chuyển sang Markdown", "confidence": 0.6, "priority": "medium"},
            {"text": "Stop loss trên TR High", "confidence": 0.9, "priority": "high"}
        ],
        "Trading Range (Biên ngang)": [
            {"text": "Giá trong biên TR, chờ breakout hoặc Spring/UT để xác định hướng", "confidence": 0.8, "priority": "high"},
            {"text": "Ưu tiên chờ: Spring + Test tại TR Low hoặc SOS qua TR High", "confidence": 0.7, "priority": "medium"},
            {"text": "Range trading: mua gần TR Low, bán gần TR High", "confidence": 0.6, "priority": "low"},
            {"text": "Stop loss ngoài TR boundaries", "confidence": 0.9, "priority": "high"}
        ],
        "Chuyển tiếp": [
            {"text": "Pha chuyển tiếp, cần thêm tín hiệu để xác định rõ hướng", "confidence": 0.5, "priority": "medium"},
            {"text": "Theo dõi volume và spread để xác định breakout direction", "confidence": 0.6, "priority": "medium"},
            {"text": "Chờ confirmation signals trước khi vào lệnh", "confidence": 0.8, "priority": "high"}
        ]
    }
    
    # Get recommendations for current phase
    recommendations = phase_templates.get(phase, phase_templates["Chuyển tiếp"])
    
    # Adjust confidence based on position in TR and recent signals
    if recent_signals:
        top_signal_score = recent_signals[0].get('score', 0)
        signal_boost = min(0.2, top_signal_score * 0.1)
        
        for rec in recommendations:
            rec['confidence'] = min(1.0, rec['confidence'] + signal_boost)
    
    # Adjust confidence based on position in TR
    if phase in ["Accumulation (Tích lũy)", "Trading Range (Biên ngang)"]:
        if position_in_tr < 0.2:  # Near TR Low
            for rec in recommendations:
                if "Spring" in rec['text'] or "TR Low" in rec['text']:
                    rec['confidence'] = min(1.0, rec['confidence'] + 0.1)
    
    return recommendations


def generate_next_steps(phase: str, position_in_tr: float, recent_signals: List[Dict]) -> List[str]:
    """Generate next steps for monitoring."""
    steps = []
    
    if recent_signals:
        top_signal = recent_signals[0]
        steps.append(f"Theo dõi tín hiệu {top_signal['type']} ngày {top_signal['date']} (score: {top_signal['score']:.2f})")
    
    if phase in ["Accumulation (Tích lũy)", "Trading Range (Biên ngang)"]:
        steps.extend([
            "Chờ Spring pattern tại TR Low",
            "Theo dõi volume surge khi test TR boundaries",
            "Xác nhận SOS breakout qua TR High"
        ])
    elif phase in ["Distribution (Phân phối)", "Trading Range (Biên ngang)"]:
        steps.extend([
            "Chờ Upthrust pattern tại TR High",
            "Theo dõi volume decline khi test TR boundaries",
            "Xác nhận SOW breakdown dưới TR Low"
        ])
    else:
        steps.extend([
            "Theo dõi continuation patterns",
            "Monitor volume và spread behavior",
            "Chờ pullback để vào lệnh tốt hơn"
        ])
    
    return steps


def assess_risk_level(phase: str, tr_confidence: float, event_score: float) -> str:
    """Assess current risk level."""
    if tr_confidence < 0.3:
        return "Cao - TR không rõ ràng"
    elif event_score > 2.0:
        return "Cao - Nhiều tín hiệu mâu thuẫn"
    elif phase in ["Markup (Tăng giá)", "Markdown (Giảm giá)"]:
        return "Trung bình - Xu hướng đã xác lập"
    elif phase in ["Accumulation (Tích lũy)", "Distribution (Phân phối)"]:
        return "Thấp - Smart money đang tích lũy/phân phối"
    else:
        return "Trung bình - Chờ confirmation"
