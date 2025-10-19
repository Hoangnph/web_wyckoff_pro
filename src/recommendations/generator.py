"""
Recommendations generator for Wyckoff analysis results.
"""

from __future__ import annotations

import pandas as pd
from typing import Dict, Any, List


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
