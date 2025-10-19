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


# ============================================================================
# PHASE 1B: WYCKOFF EVENT DETECTION
# ============================================================================

def validate_trading_range(
    df: pd.DataFrame,
    tr_low: float,
    tr_high: float,
    min_duration: int = 15,
    min_tests: int = 2
) -> Dict[str, Any]:
    """
    Validate Trading Range according to Wyckoff principles.
    
    A valid TR must have:
    - Sufficient width (> 5% of midpoint)
    - Minimum duration (>= 15 days)
    - Multiple tests at both boundaries (>= 2 each)
    
    Args:
        df: DataFrame with OHLC data
        tr_low: Trading Range low boundary
        tr_high: Trading Range high boundary
        min_duration: Minimum days in TR (default: 15)
        min_tests: Minimum tests at each boundary (default: 2)
        
    Returns:
        Dict containing:
            - valid: Boolean indicating if TR is valid
            - reason: String explaining validation result
            - width_pct: TR width as percentage of midpoint
            - high_tests: Number of tests at TR High
            - low_tests: Number of tests at TR Low
            - duration: Number of days in TR
            
    Example:
        >>> tr_validation = validate_trading_range(df, 20000, 25000)
        >>> if tr_validation['valid']:
        >>>     print(f"Valid TR with {tr_validation['duration']} days")
    """
    try:
        if tr_low == 0 or tr_high == 0:
            return {'valid': False, 'reason': 'TR không xác định'}
        
        # Check TR width (must be > 5% of midpoint)
        tr_mid = (tr_high + tr_low) / 2
        tr_width_pct = (tr_high - tr_low) / tr_mid * 100
        
        if tr_width_pct < 5:
            return {'valid': False, 'reason': f'TR quá hẹp ({tr_width_pct:.1f}%)'}
        
        # Count tests at TR boundaries (within 5% tolerance)
        tolerance = (tr_high - tr_low) * 0.05
        high_tests = ((df['high'] >= tr_high - tolerance) & (df['close'] < tr_high)).sum()
        low_tests = ((df['low'] <= tr_low + tolerance) & (df['close'] > tr_low)).sum()
        
        if high_tests < min_tests or low_tests < min_tests:
            return {
                'valid': False,
                'reason': f'Không đủ tests (High: {high_tests}, Low: {low_tests}, cần >= {min_tests})'
            }
        
        # Check duration
        in_tr = df[(df['close'] >= tr_low) & (df['close'] <= tr_high)]
        duration = len(in_tr)
        
        if duration < min_duration:
            return {'valid': False, 'reason': f'TR quá ngắn ({duration} ngày, cần >= {min_duration})'}
        
        logger.info(f"Valid TR: width={tr_width_pct:.1f}%, duration={duration} days, tests=H:{high_tests}/L:{low_tests}")
        
        return {
            'valid': True,
            'width_pct': float(tr_width_pct),
            'high_tests': int(high_tests),
            'low_tests': int(low_tests),
            'duration': int(duration)
        }
    
    except Exception as e:
        logger.error(f"Error validating trading range: {e}")
        return {'valid': False, 'reason': f'Error: {str(e)}'}


def detect_preliminary_support(df: pd.DataFrame, window: int = 50) -> Dict[str, Any]:
    """
    Detect Preliminary Support (PS) - first sign of demand entering market.
    
    PS characteristics:
    - Volume spike (> 1.5x average)
    - Price near previous low but doesn't break it
    - Occurs before Selling Climax (SC)
    
    Args:
        df: DataFrame with OHLC and volume data
        window: Number of periods to analyze (default: 50)
        
    Returns:
        Dict containing:
            - detected: Boolean indicating if PS found
            - index: Row index of PS (-1 if not found)
            - score: Confidence score (0.0-1.0)
            - date: Date of PS (if detected)
            - price: Price at PS (if detected)
            
    Example:
        >>> ps = detect_preliminary_support(df)
        >>> if ps['detected']:
        >>>     print(f"PS detected at {ps['price']} on {ps['date']}")
    """
    try:
        if len(df) < window:
            return {'detected': False, 'index': -1, 'score': 0.0}
        
        recent = df.tail(window)
        
        # Look for PS in the window (not too recent, 5-10 bars ago)
        for i in range(len(recent) - 10, len(recent) - 5):
            if i < 0:
                continue
                
            row = recent.iloc[i]
            prev_low = recent.iloc[:i]['low'].min() if i > 0 else row['low']
            
            # PS criteria:
            # 1. Volume spike
            vol_spike = row['volume'] > recent['volume'].mean() * 1.5
            # 2. Price near previous low (within 2%)
            near_low = row['low'] <= prev_low * 1.02
            # 3. Doesn't break previous low
            no_breakdown = row['close'] > prev_low
            
            if vol_spike and near_low and no_breakdown:
                logger.info(f"Preliminary Support detected at index {i}, price={row['close']:.0f}")
                return {
                    'detected': True,
                    'index': i,
                    'score': 0.7,
                    'date': row.get('date', ''),
                    'price': float(row['close'])
                }
        
        return {'detected': False, 'index': -1, 'score': 0.0}
    
    except Exception as e:
        logger.error(f"Error detecting preliminary support: {e}")
        return {'detected': False, 'index': -1, 'score': 0.0}


def detect_last_point_of_support(df: pd.DataFrame, tr_high: float, window: int = 20) -> Dict[str, Any]:
    """
    Detect Last Point of Support (LPS) - final test before Markup.
    
    LPS characteristics:
    - Occurs after SOS (Sign of Strength)
    - Small pullback with declining volume
    - Price stays above TR High support
    - Indicates readiness for Markup phase
    
    Args:
        df: DataFrame with OHLC and volume data
        tr_high: Trading Range high boundary
        window: Number of recent periods to check (default: 20)
        
    Returns:
        Dict containing:
            - detected: Boolean indicating if LPS found
            - index: Row index of LPS
            - score: Confidence score (0.0-1.0)
            - date: Date of LPS
            - price: Price at LPS
            
    Example:
        >>> lps = detect_last_point_of_support(df, tr_high=25000)
        >>> if lps['detected']:
        >>>     print("LPS confirmed - Markup phase likely")
    """
    try:
        if len(df) < window or tr_high == 0:
            return {'detected': False, 'index': -1, 'score': 0.0}
        
        recent = df.tail(window)
        
        # Look for LPS in recent bars
        for i in range(len(recent) - 5, len(recent)):
            if i < 1:
                continue
                
            row = recent.iloc[i]
            prev_row = recent.iloc[i-1]
            
            # LPS criteria:
            # 1. Near TR High (within 5%)
            near_tr_high = row['close'] >= tr_high * 0.95
            # 2. Small pullback
            pullback = row['close'] < prev_row['close']
            # 3. Low volume (< 80% average)
            low_volume = row['volume'] < recent['volume'].mean() * 0.8
            # 4. Stays above support (TR High * 0.90)
            above_support = row['low'] > tr_high * 0.90
            
            if near_tr_high and pullback and low_volume and above_support:
                logger.info(f"Last Point of Support detected at index {i}, price={row['close']:.0f}")
                return {
                    'detected': True,
                    'index': i,
                    'score': 0.8,
                    'date': row.get('date', ''),
                    'price': float(row['close'])
                }
        
        return {'detected': False, 'index': -1, 'score': 0.0}
    
    except Exception as e:
        logger.error(f"Error detecting last point of support: {e}")
        return {'detected': False, 'index': -1, 'score': 0.0}


def detect_backup_to_edge(
    df: pd.DataFrame,
    tr_high: float,
    tr_low: float,
    window: int = 10
) -> Dict[str, Any]:
    """
    Detect Backup to the Edge (BU) - pullback after breakout.
    
    BU characteristics:
    - Occurs after breakout above TR High
    - Price pulls back to test TR High as support
    - Low volume on pullback
    - Confirms breakout validity
    
    Args:
        df: DataFrame with OHLC and volume data
        tr_high: Trading Range high boundary
        tr_low: Trading Range low boundary
        window: Number of recent periods to check (default: 10)
        
    Returns:
        Dict containing:
            - detected: Boolean indicating if BU found
            - index: Row index of BU
            - score: Confidence score (0.0-1.0)
            - date: Date of BU
            - price: Price at BU
            
    Example:
        >>> bu = detect_backup_to_edge(df, tr_high=25000, tr_low=20000)
        >>> if bu['detected']:
        >>>     print("Backup confirmed - breakout is valid")
    """
    try:
        if len(df) < window or tr_high == 0:
            return {'detected': False, 'index': -1, 'score': 0.0}
        
        recent = df.tail(window)
        
        # First, find if there was a breakout
        breakout_idx = -1
        for i in range(len(recent)):
            if recent.iloc[i]['close'] > tr_high:
                breakout_idx = i
                break
        
        if breakout_idx == -1 or breakout_idx >= len(recent) - 2:
            return {'detected': False, 'index': -1, 'score': 0.0}
        
        # Look for pullback after breakout
        for i in range(breakout_idx + 1, len(recent)):
            row = recent.iloc[i]
            
            # BU criteria:
            # 1. Pullback to near TR High (within 3%)
            near_tr_high = abs(row['low'] - tr_high) / tr_high < 0.03
            # 2. Low volume (< 90% average)
            low_volume = row['volume'] < recent['volume'].mean() * 0.9
            # 3. Holds above TR High
            holds_support = row['close'] > tr_high
            
            if near_tr_high and low_volume and holds_support:
                logger.info(f"Backup to Edge detected at index {i}, price={row['close']:.0f}")
                return {
                    'detected': True,
                    'index': i,
                    'score': 0.75,
                    'date': row.get('date', ''),
                    'price': float(row['close'])
                }
        
        return {'detected': False, 'index': -1, 'score': 0.0}
    
    except Exception as e:
        logger.error(f"Error detecting backup to edge: {e}")
        return {'detected': False, 'index': -1, 'score': 0.0}


def validate_multiple_secondary_tests(
    df: pd.DataFrame,
    tr_low: float,
    tr_high: float,
    min_tests: int = 2
) -> Dict[str, Any]:
    """
    Validate multiple Secondary Tests (ST) - Wyckoff requires 2-3 STs.
    
    ST characteristics:
    - Tests TR Low with lower volume than SC
    - Price holds above TR Low
    - Each ST should have lower volume than previous
    - Indicates supply absorption
    
    Args:
        df: DataFrame with OHLC and volume data
        tr_low: Trading Range low boundary
        tr_high: Trading Range high boundary
        min_tests: Minimum number of STs required (default: 2)
        
    Returns:
        Dict containing:
            - valid: Boolean indicating if sufficient STs found
            - count: Number of STs detected
            - tests: List of ST details (index, date, price, volume)
            
    Example:
        >>> st_validation = validate_multiple_secondary_tests(df, 20000, 25000)
        >>> if st_validation['valid']:
        >>>     print(f"Found {st_validation['count']} Secondary Tests")
    """
    try:
        if tr_low == 0 or tr_high == 0:
            return {'valid': False, 'count': 0, 'tests': []}
        
        st_tests = []
        tolerance = (tr_high - tr_low) * 0.05  # 5% tolerance
        
        # Find all ST candidates
        for i in range(len(df)):
            row = df.iloc[i]
            
            # ST criteria:
            # 1. Near TR Low (within 5%)
            near_tr_low = abs(row['low'] - tr_low) / tr_low < 0.05
            # 2. Not climax volume (< 1.2x average)
            lower_volume = row['volume'] < df['volume'].tail(50).mean() * 1.2
            # 3. Holds above TR Low
            holds_above = row['close'] > tr_low
            
            if near_tr_low and lower_volume and holds_above:
                st_tests.append({
                    'index': i,
                    'date': row.get('date', ''),
                    'price': float(row['close']),
                    'volume': float(row['volume'])
                })
        
        # Keep only last 3 STs if more found
        if len(st_tests) > 3:
            st_tests = st_tests[-3:]
        
        is_valid = len(st_tests) >= min_tests
        
        if is_valid:
            logger.info(f"Found {len(st_tests)} Secondary Tests (valid: {is_valid})")
        
        return {
            'valid': is_valid,
            'count': len(st_tests),
            'tests': st_tests
        }
    
    except Exception as e:
        logger.error(f"Error validating secondary tests: {e}")
        return {'valid': False, 'count': 0, 'tests': []}


def calculate_price_target_horizontal_count(
    df: pd.DataFrame,
    tr_low: float,
    tr_high: float
) -> Dict[str, Any]:
    """
    Calculate price targets using Horizontal Count method (Point & Figure).
    
    Wyckoff formula: Target = Breakout Point + (TR Width × Count Factor)
    Count factor based on TR duration and volume accumulation.
    
    Args:
        df: DataFrame with OHLC and volume data
        tr_low: Trading Range low boundary
        tr_high: Trading Range high boundary
        
    Returns:
        Dict containing:
            - markup_target: Target price for Markup phase
            - markdown_target: Target price for Markdown phase
            - tr_duration: Number of days in TR
            - count_factor: Calculated count factor
            - confidence: Confidence in projection (0.0-1.0)
            
    Example:
        >>> targets = calculate_price_target_horizontal_count(df, 20000, 25000)
        >>> print(f"Markup target: {targets['markup_target']:.0f}")
    """
    try:
        if tr_low == 0 or tr_high == 0:
            return {
                'markup_target': 0,
                'markdown_target': 0,
                'tr_duration': 0,
                'count_factor': 0,
                'confidence': 0
            }
        
        # Count days in TR
        in_tr = df[(df['close'] >= tr_low) & (df['close'] <= tr_high)]
        tr_duration = len(in_tr)
        
        # Calculate volume factor
        avg_volume = in_tr['volume'].mean()
        total_volume = in_tr['volume'].sum()
        volume_factor = total_volume / (avg_volume * len(df)) if len(df) > 0 else 1.0
        
        # Count factor: Duration × Volume Factor (normalized by 20 days)
        count_factor = (tr_duration / 20) * volume_factor
        
        # Calculate targets
        tr_width = tr_high - tr_low
        markup_target = tr_high + (tr_width * count_factor)
        markdown_target = tr_low - (tr_width * count_factor)
        
        # Confidence based on TR quality
        confidence = min(1.0, count_factor / 2)
        
        logger.info(f"Price targets calculated: Markup={markup_target:.0f}, Markdown={markdown_target:.0f}, confidence={confidence:.2f}")
        
        return {
            'markup_target': float(markup_target),
            'markdown_target': float(markdown_target),
            'tr_duration': int(tr_duration),
            'count_factor': float(count_factor),
            'confidence': float(confidence)
        }
    
    except Exception as e:
        logger.error(f"Error calculating price targets: {e}")
        return {
            'markup_target': 0,
            'markdown_target': 0,
            'tr_duration': 0,
            'count_factor': 0,
            'confidence': 0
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
