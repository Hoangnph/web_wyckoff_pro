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


# ============================================================================
# PHASE 1C: ADVANCED ANALYSIS
# ============================================================================

def calculate_phase_strength(df: pd.DataFrame, phase: str, latest: pd.Series) -> float:
    """
    Calculate Wyckoff phase strength (0-1 scale).
    
    Phase strength indicates how well the current phase aligns with Wyckoff principles:
    - Event Score: Higher event scores indicate stronger phase signals
    - Volume Pattern: Volume should support the phase (bullish for Accumulation/Markup)
    - Effort vs Result: EVR should be appropriate for the phase
    - Position in TR: Position should align with phase expectations
    
    Args:
        df: DataFrame with OHLCV data
        phase: Current Wyckoff phase
        latest: Latest row data (pd.Series)
        
    Returns:
        Phase strength (0.0-1.0)
        
    Example:
        >>> strength = calculate_phase_strength(df, "Accumulation (Tích lũy)", latest_row)
        >>> print(f"Phase strength: {strength:.2f}")
    """
    try:
        strength = 0.5  # Base strength
        
        # Event Score contribution (0-0.3)
        event_score = latest.get('event_score', 0)
        strength += min(0.3, event_score * 0.1)
        
        # Volume pattern analysis
        vol_pattern = analyze_volume_pattern(df)
        
        # Volume bias should align with phase
        if phase.startswith('Accumulation') or phase.startswith('Markup'):
            if vol_pattern['bias'] == 'bullish':
                strength += 0.2
            elif vol_pattern['bias'] == 'bearish':
                strength -= 0.1
        elif phase.startswith('Distribution') or phase.startswith('Markdown'):
            if vol_pattern['bias'] == 'bearish':
                strength += 0.2
            elif vol_pattern['bias'] == 'bullish':
                strength -= 0.1
        
        # EVR analysis
        evr = calculate_effort_vs_result(df)
        if phase.startswith('Accumulation') and evr > 1.5:
            strength += 0.1  # High effort, low result = accumulation
        elif phase.startswith('Markup') and evr < 1.2:
            strength += 0.1  # Low effort, high result = markup
        
        # Volume climax/dry-up signals
        if vol_pattern['has_climax']:
            if phase.startswith('Accumulation') or phase.startswith('Distribution'):
                strength += 0.1  # Climax expected in TR phases
        if vol_pattern['has_dryup']:
            if phase.startswith('Accumulation'):
                strength += 0.1  # Dry-up before breakout
        
        # Ensure strength is within bounds
        strength = max(0.0, min(1.0, strength))
        
        logger.debug(f"Phase strength calculated: {strength:.2f} for {phase}")
        
        return float(strength)
        
    except Exception as e:
        logger.error(f"Error calculating phase strength: {e}")
        return 0.5  # Safe default


def classify_accumulation_type(df: pd.DataFrame, tr_low: float, tr_high: float) -> Dict[str, Any]:
    """
    Classify Accumulation phase type (Initial vs Re-accumulation).
    
    Wyckoff distinguishes between:
    - Initial Accumulation: First accumulation after Markdown
    - Re-accumulation: Secondary accumulation during Markup
    
    Args:
        df: DataFrame with OHLCV data
        tr_low: Trading Range low price
        tr_high: Trading Range high price
        
    Returns:
        Dict containing:
        - type: 'initial' or 're-accumulation'
        - confidence: Classification confidence (0-1)
        - context: Market context description
        - factors: Contributing factors
        
    Example:
        >>> acc_type = classify_accumulation_type(df, 100, 120)
        >>> print(f"Accumulation type: {acc_type['type']}")
    """
    try:
        if tr_low == 0 or tr_high == 0:
            return {
                'type': 'unknown',
                'confidence': 0.0,
                'context': 'Invalid TR',
                'factors': ['Invalid TR values']
            }
        
        # Look for previous Markup phase (indicates Re-accumulation)
        recent_data = df.tail(100)  # Look back 100 days
        
        # Check for previous high above current TR
        prev_high = recent_data['high'].max()
        tr_mid = (tr_high + tr_low) / 2
        
        # If previous high is significantly above TR, likely Re-accumulation
        if prev_high > tr_high * 1.15:  # 15% above TR high
            confidence = min(0.9, (prev_high - tr_high) / tr_mid)
            
            return {
                'type': 're-accumulation',
                'confidence': float(confidence),
                'context': 'Secondary accumulation during Markup phase',
                'factors': [
                    f'Previous high: {prev_high:.2f}',
                    f'TR high: {tr_high:.2f}',
                    f'Gap: {((prev_high - tr_high) / tr_mid * 100):.1f}%'
                ]
            }
        
        # Check for recent Markdown phase (indicates Initial Accumulation)
        # Look for significant decline before current TR
        if len(recent_data) >= 50:
            early_data = recent_data.head(50)
            late_data = recent_data.tail(20)
            
            early_avg = early_data['close'].mean()
            late_avg = late_data['close'].mean()
            
            decline_pct = (early_avg - late_avg) / early_avg * 100
            
            if decline_pct > 20:  # 20% decline suggests Initial Accumulation
                confidence = min(0.9, decline_pct / 50)  # Normalize to 50% decline
                
                return {
                    'type': 'initial',
                    'confidence': float(confidence),
                    'context': 'First accumulation after significant decline',
                    'factors': [
                        f'Decline: {decline_pct:.1f}%',
                        f'Early avg: {early_avg:.2f}',
                        f'Late avg: {late_avg:.2f}'
                    ]
                }
        
        # Default to Initial if unclear
        return {
            'type': 'initial',
            'confidence': 0.5,
            'context': 'Unclear classification, defaulting to initial',
            'factors': ['Insufficient data for clear classification']
        }
        
    except Exception as e:
        logger.error(f"Error classifying accumulation type: {e}")
        return {
            'type': 'unknown',
            'confidence': 0.0,
            'context': f'Error: {str(e)}',
            'factors': [f'Error: {str(e)}']
        }


def classify_distribution_type(df: pd.DataFrame, tr_low: float, tr_high: float) -> Dict[str, Any]:
    """
    Classify Distribution phase type (Initial vs Re-distribution).
    
    Wyckoff distinguishes between:
    - Initial Distribution: First distribution after Markup
    - Re-distribution: Secondary distribution during Markdown
    
    Args:
        df: DataFrame with OHLCV data
        tr_low: Trading Range low price
        tr_high: Trading Range high price
        
    Returns:
        Dict containing:
        - type: 'initial' or 're-distribution'
        - confidence: Classification confidence (0-1)
        - context: Market context description
        - factors: Contributing factors
        
    Example:
        >>> dist_type = classify_distribution_type(df, 100, 120)
        >>> print(f"Distribution type: {dist_type['type']}")
    """
    try:
        if tr_low == 0 or tr_high == 0:
            return {
                'type': 'unknown',
                'confidence': 0.0,
                'context': 'Invalid TR',
                'factors': ['Invalid TR values']
            }
        
        # Look for previous Markdown phase (indicates Re-distribution)
        recent_data = df.tail(100)  # Look back 100 days
        
        # Check for previous low below current TR
        prev_low = recent_data['low'].min()
        tr_mid = (tr_high + tr_low) / 2
        
        # If previous low is significantly below TR, likely Re-distribution
        if prev_low < tr_low * 0.85:  # 15% below TR low
            confidence = min(0.9, (tr_low - prev_low) / tr_mid)
            
            return {
                'type': 're-distribution',
                'confidence': float(confidence),
                'context': 'Secondary distribution during Markdown phase',
                'factors': [
                    f'Previous low: {prev_low:.2f}',
                    f'TR low: {tr_low:.2f}',
                    f'Gap: {((tr_low - prev_low) / tr_mid * 100):.1f}%'
                ]
            }
        
        # Check for recent Markup phase (indicates Initial Distribution)
        # Look for significant rise before current TR
        if len(recent_data) >= 50:
            early_data = recent_data.head(50)
            late_data = recent_data.tail(20)
            
            early_avg = early_data['close'].mean()
            late_avg = late_data['close'].mean()
            
            rise_pct = (late_avg - early_avg) / early_avg * 100
            
            if rise_pct > 20:  # 20% rise suggests Initial Distribution
                confidence = min(0.9, rise_pct / 50)  # Normalize to 50% rise
                
                return {
                    'type': 'initial',
                    'confidence': float(confidence),
                    'context': 'First distribution after significant rise',
                    'factors': [
                        f'Rise: {rise_pct:.1f}%',
                        f'Early avg: {early_avg:.2f}',
                        f'Late avg: {late_avg:.2f}'
                    ]
                }
        
        # Default to Initial if unclear
        return {
            'type': 'initial',
            'confidence': 0.5,
            'context': 'Unclear classification, defaulting to initial',
            'factors': ['Insufficient data for clear classification']
        }
        
    except Exception as e:
        logger.error(f"Error classifying distribution type: {e}")
        return {
            'type': 'unknown',
            'confidence': 0.0,
            'context': f'Error: {str(e)}',
            'factors': [f'Error: {str(e)}']
        }


def calculate_market_correlation(df: pd.DataFrame, vnindex_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Calculate correlation between stock and VN-Index.
    
    Market correlation analysis helps understand:
    - Whether stock moves with market (correlated) or independently (divergent)
    - Market regime impact on stock performance
    - Relative strength/weakness vs market
    
    Args:
        df: Stock DataFrame with OHLCV data
        vnindex_df: VN-Index DataFrame with OHLCV data
        
    Returns:
        Dict containing:
        - correlation: Pearson correlation coefficient (-1 to 1)
        - correlation_strength: 'strong', 'moderate', 'weak'
        - market_regime: 'bull', 'bear', 'sideways'
        - relative_strength: Stock performance vs VN-Index
        - divergence_signals: List of divergence signals
        
    Example:
        >>> correlation = calculate_market_correlation(stock_df, vni_df)
        >>> print(f"Correlation: {correlation['correlation']:.3f}")
    """
    try:
        if df.empty or vnindex_df.empty:
            logger.debug("Empty dataframes for correlation calculation")
            return {
                'correlation': 0.0,
                'correlation_strength': 'unknown',
                'market_regime': 'unknown',
                'relative_strength': 0.0,
                'divergence_signals': [],
                'error': 'Empty dataframes'
            }
        
        # Align data by date (assuming both have 'date' column or datetime index)
        if 'date' in df.columns and 'date' in vnindex_df.columns:
            df_aligned = df.set_index('date')
            vni_aligned = vnindex_df.set_index('date')
        else:
            df_aligned = df
            vni_aligned = vnindex_df
        
        # Find common date range
        common_dates = df_aligned.index.intersection(vni_aligned.index)
        
        if len(common_dates) < 30:  # Need at least 30 days for reliable correlation
            logger.debug(f"Insufficient common dates: {len(common_dates)}")
            return {
                'correlation': 0.0,
                'correlation_strength': 'unknown',
                'market_regime': 'unknown',
                'relative_strength': 0.0,
                'divergence_signals': [],
                'error': f'Insufficient common dates: {len(common_dates)}'
            }
        
        # Get aligned data
        stock_prices = df_aligned.loc[common_dates, 'close']
        vni_prices = vni_aligned.loc[common_dates, 'close']
        
        # Calculate daily returns
        stock_returns = stock_prices.pct_change().dropna()
        vni_returns = vni_prices.pct_change().dropna()
        
        # Align returns
        common_returns = stock_returns.index.intersection(vni_returns.index)
        stock_returns = stock_returns.loc[common_returns]
        vni_returns = vni_returns.loc[common_returns]
        
        if len(stock_returns) < 20:
            logger.debug(f"Insufficient return data: {len(stock_returns)}")
            return {
                'correlation': 0.0,
                'correlation_strength': 'unknown',
                'market_regime': 'unknown',
                'relative_strength': 0.0,
                'divergence_signals': [],
                'error': f'Insufficient return data: {len(stock_returns)}'
            }
        
        # Calculate correlation
        correlation = stock_returns.corr(vni_returns)
        
        # Determine correlation strength
        if abs(correlation) >= 0.7:
            correlation_strength = 'strong'
        elif abs(correlation) >= 0.4:
            correlation_strength = 'moderate'
        else:
            correlation_strength = 'weak'
        
        # Determine market regime
        vni_total_return = (vni_prices.iloc[-1] - vni_prices.iloc[0]) / vni_prices.iloc[0] * 100
        
        if vni_total_return > 10:
            market_regime = 'bull'
        elif vni_total_return < -10:
            market_regime = 'bear'
        else:
            market_regime = 'sideways'
        
        # Calculate relative strength
        stock_total_return = (stock_prices.iloc[-1] - stock_prices.iloc[0]) / stock_prices.iloc[0] * 100
        relative_strength = stock_total_return - vni_total_return
        
        # Detect divergence signals
        divergence_signals = []
        
        # Recent divergence (last 20 days)
        recent_stock = stock_returns.tail(20)
        recent_vni = vni_returns.tail(20)
        
        recent_correlation = recent_stock.corr(recent_vni)
        
        if abs(recent_correlation - correlation) > 0.3:
            if recent_correlation < correlation:
                divergence_signals.append('Recent divergence (weakening correlation)')
            else:
                divergence_signals.append('Recent convergence (strengthening correlation)')
        
        # Performance divergence
        if relative_strength > 20:
            divergence_signals.append('Strong outperformance vs VN-Index')
        elif relative_strength < -20:
            divergence_signals.append('Strong underperformance vs VN-Index')
        
        logger.info(f"Market correlation calculated: {correlation:.3f} ({correlation_strength}), Relative strength: {relative_strength:.1f}%")
        
        return {
            'correlation': float(correlation),
            'correlation_strength': correlation_strength,
            'market_regime': market_regime,
            'relative_strength': float(relative_strength),
            'divergence_signals': divergence_signals,
            'data_points': len(stock_returns)
        }
        
    except Exception as e:
        logger.error(f"Error calculating market correlation: {e}")
        return {
            'correlation': 0.0,
            'correlation_strength': 'unknown',
            'market_regime': 'unknown',
            'relative_strength': 0.0,
            'divergence_signals': [],
            'error': str(e)
        }


def assess_market_divergence(df: pd.DataFrame, vnindex_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Assess market divergence signals for Wyckoff analysis.
    
    Divergence analysis helps identify:
    - Stock vs market performance divergence
    - Volume divergence (stock volume vs market volume)
    - Momentum divergence (price momentum vs market momentum)
    
    Args:
        df: Stock DataFrame with OHLCV data
        vnindex_df: VN-Index DataFrame with OHLCV data
        
    Returns:
        Dict containing:
        - price_divergence: Price performance divergence
        - volume_divergence: Volume pattern divergence
        - momentum_divergence: Momentum divergence
        - divergence_signals: List of specific divergence signals
        - wyckoff_implications: Wyckoff analysis implications
        
    Example:
        >>> divergence = assess_market_divergence(stock_df, vni_df)
        >>> print(f"Divergence signals: {len(divergence['divergence_signals'])}")
    """
    try:
        if df.empty or vnindex_df.empty:
            return {
                'price_divergence': 'unknown',
                'volume_divergence': 'unknown',
                'momentum_divergence': 'unknown',
                'divergence_signals': [],
                'wyckoff_implications': [],
                'error': 'Empty dataframes'
            }
        
        # Get correlation data
        correlation_data = calculate_market_correlation(df, vnindex_df)
        
        if 'error' in correlation_data:
            return {
                'price_divergence': 'unknown',
                'volume_divergence': 'unknown',
                'momentum_divergence': 'unknown',
                'divergence_signals': [],
                'wyckoff_implications': [],
                'error': correlation_data['error']
            }
        
        divergence_signals = []
        wyckoff_implications = []
        
        # Price divergence analysis
        relative_strength = correlation_data['relative_strength']
        correlation = correlation_data['correlation']
        
        if abs(relative_strength) > 15:  # Significant performance difference
            if relative_strength > 0:
                price_divergence = 'bullish'
                divergence_signals.append(f'Stock outperforming VN-Index by {relative_strength:.1f}%')
                wyckoff_implications.append('Potential accumulation or markup phase')
            else:
                price_divergence = 'bearish'
                divergence_signals.append(f'Stock underperforming VN-Index by {abs(relative_strength):.1f}%')
                wyckoff_implications.append('Potential distribution or markdown phase')
        else:
            price_divergence = 'neutral'
        
        # Volume divergence analysis
        if len(df) >= 20 and len(vnindex_df) >= 20:
            stock_vol_trend = analyze_volume_pattern(df)
            vni_vol_trend = analyze_volume_pattern(vnindex_df)
            
            if stock_vol_trend['trend'] != vni_vol_trend['trend']:
                volume_divergence = 'divergent'
                divergence_signals.append(f"Volume trend divergence: Stock {stock_vol_trend['trend']} vs VN-Index {vni_vol_trend['trend']}")
                
                if stock_vol_trend['trend'] == 'increasing' and vni_vol_trend['trend'] == 'decreasing':
                    wyckoff_implications.append('Stock showing accumulation while market distributing')
                elif stock_vol_trend['trend'] == 'decreasing' and vni_vol_trend['trend'] == 'increasing':
                    wyckoff_implications.append('Stock showing distribution while market accumulating')
            else:
                volume_divergence = 'aligned'
        else:
            volume_divergence = 'unknown'
        
        # Momentum divergence analysis
        stock_momentum = calculate_price_momentum(df)
        vni_momentum = calculate_price_momentum(vnindex_df)
        
        if abs(stock_momentum - vni_momentum) > 0.5:  # Significant momentum difference
            momentum_divergence = 'divergent'
            divergence_signals.append(f"Momentum divergence: Stock {stock_momentum:.3f} vs VN-Index {vni_momentum:.3f}")
            
            if stock_momentum > vni_momentum:
                wyckoff_implications.append('Stock momentum stronger than market - potential markup')
            else:
                wyckoff_implications.append('Stock momentum weaker than market - potential markdown')
        else:
            momentum_divergence = 'aligned'
        
        # Overall divergence assessment
        if len(divergence_signals) >= 2:
            overall_divergence = 'high'
            wyckoff_implications.append('Multiple divergence signals - high probability of phase change')
        elif len(divergence_signals) == 1:
            overall_divergence = 'moderate'
        else:
            overall_divergence = 'low'
            wyckoff_implications.append('Low divergence - stock following market trend')
        
        logger.info(f"Market divergence assessed: {overall_divergence} ({len(divergence_signals)} signals)")
        
        return {
            'price_divergence': price_divergence,
            'volume_divergence': volume_divergence,
            'momentum_divergence': momentum_divergence,
            'divergence_signals': divergence_signals,
            'wyckoff_implications': wyckoff_implications,
            'overall_divergence': overall_divergence,
            'correlation_data': correlation_data
        }
        
    except Exception as e:
        logger.error(f"Error assessing market divergence: {e}")
        return {
            'price_divergence': 'unknown',
            'volume_divergence': 'unknown',
            'momentum_divergence': 'unknown',
            'divergence_signals': [],
            'wyckoff_implications': [],
            'error': str(e)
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


# ============================================================================
# PHASE 1D: CORE WYCKOFF LOGIC
# ============================================================================

def determine_wyckoff_phase(df: pd.DataFrame, summary: Dict[str, Any], latest: pd.Series) -> str:
    """
    Determine current Wyckoff phase using comprehensive analysis.
    
    This improved version considers:
    - Price position in Trading Range
    - Recent Wyckoff events (SOS/SOW, Spring/UT, SC/BC, AR, ST)
    - Volume patterns and EVR analysis
    - Market correlation and divergence signals
    - Phase strength calculation
    
    Args:
        df: DataFrame with OHLCV data and Wyckoff events
        summary: Summary statistics including TR boundaries
        latest: Latest row data (pd.Series)
        
    Returns:
        Wyckoff phase string
        
    Example:
        >>> phase = determine_wyckoff_phase(df, summary, latest_row)
        >>> print(f"Current phase: {phase}")
    """
    try:
        tr_low = summary.get('tr_low', 0)
        tr_high = summary.get('tr_high', 0)
        current_price = latest['close']
        
        if tr_low == 0 or tr_high == 0:
            logger.debug("Invalid TR boundaries for phase determination")
            return "Chưa xác định"
        
        # Calculate position in TR (0-1 scale)
        tr_width = tr_high - tr_low
        position_in_tr = (current_price - tr_low) / tr_width if tr_width > 0 else 0.5
        
        # Analyze recent data (last 20 days)
        recent_df = df.tail(20)
        
        # Event analysis
        has_strong_sos = recent_df['sos_sow'].max() > 0.7
        has_strong_spring = recent_df['spring_ut'].max() > 0.7
        has_sc_bc = recent_df['sc_bc'].max() > 0.5
        has_ar = recent_df['ar'].max() > 0.5
        has_st = recent_df['st'].max() > 0.5
        
        # Volume analysis
        vol_pattern = analyze_volume_pattern(df)
        evr = calculate_effort_vs_result(df)
        
        # Price momentum
        momentum = calculate_price_momentum(df)
        
        # Determine phase based on comprehensive analysis
        phase_scores = {
            'Accumulation (Tích lũy)': 0.0,
            'Distribution (Phân phối)': 0.0,
            'Markup (Tăng giá)': 0.0,
            'Markdown (Giảm giá)': 0.0,
            'Trading Range (Biên ngang)': 0.0
        }
        
        # Accumulation scoring
        if position_in_tr < 0.4:  # Lower part of TR
            phase_scores['Accumulation (Tích lũy)'] += 0.3
            
            if has_strong_spring:
                phase_scores['Accumulation (Tích lũy)'] += 0.4
            if vol_pattern['bias'] == 'bullish':
                phase_scores['Accumulation (Tích lũy)'] += 0.2
            if evr > 1.5:  # High effort, low result
                phase_scores['Accumulation (Tích lũy)'] += 0.2
            if vol_pattern['has_dryup']:
                phase_scores['Accumulation (Tích lũy)'] += 0.1
        
        # Distribution scoring
        if position_in_tr > 0.6:  # Upper part of TR
            phase_scores['Distribution (Phân phối)'] += 0.3
            
            if vol_pattern['bias'] == 'bearish':
                phase_scores['Distribution (Phân phối)'] += 0.2
            if evr > 1.5:  # High effort, low result
                phase_scores['Distribution (Phân phối)'] += 0.2
            if has_sc_bc:
                phase_scores['Distribution (Phân phối)'] += 0.2
        
        # Markup scoring
        if current_price > tr_high * 1.02:  # Above TR with margin
            phase_scores['Markup (Tăng giá)'] += 0.4
            
            if has_strong_sos:
                phase_scores['Markup (Tăng giá)'] += 0.3
            if momentum > 0:
                phase_scores['Markup (Tăng giá)'] += 0.2
            if vol_pattern['bias'] == 'bullish':
                phase_scores['Markup (Tăng giá)'] += 0.1
        
        # Markdown scoring
        if current_price < tr_low * 0.98:  # Below TR with margin
            phase_scores['Markdown (Giảm giá)'] += 0.4
            
            if momentum < 0:
                phase_scores['Markdown (Giảm giá)'] += 0.2
            if vol_pattern['bias'] == 'bearish':
                phase_scores['Markdown (Giảm giá)'] += 0.1
            if has_sc_bc:
                phase_scores['Markdown (Giảm giá)'] += 0.2
        
        # Trading Range scoring
        if 0.2 <= position_in_tr <= 0.8:  # Middle range
            phase_scores['Trading Range (Biên ngang)'] += 0.3
            
            if not has_strong_sos and not has_strong_spring:
                phase_scores['Trading Range (Biên ngang)'] += 0.2
            if vol_pattern['trend'] == 'stable':
                phase_scores['Trading Range (Biên ngang)'] += 0.1
        
        # Find phase with highest score
        best_phase = max(phase_scores, key=phase_scores.get)
        best_score = phase_scores[best_phase]
        
        # If no clear winner, return transition
        if best_score < 0.3:
            logger.debug(f"Low phase confidence: {best_score:.2f}, returning transition")
            return "Chuyển tiếp"
        
        logger.info(f"Phase determined: {best_phase} (score: {best_score:.2f})")
        return best_phase
        
    except Exception as e:
        logger.error(f"Error determining Wyckoff phase: {e}")
        return "Chưa xác định"


def identify_wyckoff_schematic_phase(df: pd.DataFrame, phase: str, tr_low: float, tr_high: float) -> Dict[str, Any]:
    """
    Identify Wyckoff Schematic Phase (A, B, C, D, E).
    
    Wyckoff schematics provide detailed phase breakdown:
    - Phase A: Preliminary Support/Resistance
    - Phase B: Building the Cause
    - Phase C: The Spring/Upthrust
    - Phase D: Sign of Strength/Weakness
    - Phase E: Markup/Markdown
    
    Args:
        df: DataFrame with OHLCV data
        phase: Current Wyckoff phase
        tr_low: Trading Range low price
        tr_high: Trading Range high price
        
    Returns:
        Dict containing:
        - schematic_phase: A, B, C, D, or E
        - description: Phase description
        - confidence: Identification confidence (0-1)
        - characteristics: List of phase characteristics
        
    Example:
        >>> schematic = identify_wyckoff_schematic_phase(df, "Accumulation", 100, 120)
        >>> print(f"Schematic phase: {schematic['schematic_phase']}")
    """
    try:
        if tr_low == 0 or tr_high == 0:
            return {
                'schematic_phase': 'Unknown',
                'description': 'Invalid TR boundaries',
                'confidence': 0.0,
                'characteristics': []
            }
        
        recent_df = df.tail(30)  # Look at recent 30 days
        current_price = df['close'].iloc[-1]
        tr_mid = (tr_high + tr_low) / 2
        
        # Analyze recent events
        has_ps = detect_preliminary_support(df)['detected']
        has_spring = recent_df['spring_ut'].max() > 0.7
        has_sos = recent_df['sos_sow'].max() > 0.7
        has_lps = detect_last_point_of_support(df, tr_high)['detected']
        
        # Position analysis
        position_in_tr = (current_price - tr_low) / (tr_high - tr_low)
        
        # Volume analysis
        vol_pattern = analyze_volume_pattern(df)
        
        if phase.startswith('Accumulation'):
            # Phase A: Preliminary Support
            if has_ps and position_in_tr < 0.3:
                return {
                    'schematic_phase': 'A',
                    'description': 'Preliminary Support - First signs of demand',
                    'confidence': 0.8,
                    'characteristics': [
                        'Volume spike at support',
                        'Price holds above previous low',
                        'Early accumulation signs'
                    ]
                }
            
            # Phase B: Building the Cause
            elif 0.2 <= position_in_tr <= 0.6 and vol_pattern['trend'] == 'stable':
                return {
                    'schematic_phase': 'B',
                    'description': 'Building the Cause - Accumulation continues',
                    'confidence': 0.7,
                    'characteristics': [
                        'Sideways price action',
                        'Stable volume',
                        'Building accumulation base'
                    ]
                }
            
            # Phase C: The Spring
            elif has_spring and position_in_tr < 0.4:
                return {
                    'schematic_phase': 'C',
                    'description': 'The Spring - Final shakeout before markup',
                    'confidence': 0.9,
                    'characteristics': [
                        'Spring below TR low',
                        'Quick recovery',
                        'Volume confirmation'
                    ]
                }
            
            # Phase D: Sign of Strength
            elif has_sos and position_in_tr > 0.5:
                return {
                    'schematic_phase': 'D',
                    'description': 'Sign of Strength - Breakout preparation',
                    'confidence': 0.8,
                    'characteristics': [
                        'Strong upward move',
                        'Volume expansion',
                        'Approaching TR high'
                    ]
                }
            
            # Phase E: Markup
            elif current_price > tr_high:
                return {
                    'schematic_phase': 'E',
                    'description': 'Markup - Uptrend begins',
                    'confidence': 0.9,
                    'characteristics': [
                        'Breakout above TR high',
                        'Volume confirmation',
                        'Uptrend established'
                    ]
                }
            
            else:
                return {
                    'schematic_phase': 'B',
                    'description': 'Building the Cause - General accumulation',
                    'confidence': 0.5,
                    'characteristics': ['Accumulation phase in progress']
                }
        
        elif phase.startswith('Distribution'):
            # Similar logic for Distribution phases
            if position_in_tr > 0.7:
                return {
                    'schematic_phase': 'A',
                    'description': 'Preliminary Resistance - First signs of supply',
                    'confidence': 0.8,
                    'characteristics': [
                        'Volume spike at resistance',
                        'Price holds below previous high',
                        'Early distribution signs'
                    ]
                }
            elif 0.4 <= position_in_tr <= 0.8:
                return {
                    'schematic_phase': 'B',
                    'description': 'Building the Cause - Distribution continues',
                    'confidence': 0.7,
                    'characteristics': [
                        'Sideways price action',
                        'Stable volume',
                        'Building distribution base'
                    ]
                }
            elif current_price < tr_low:
                return {
                    'schematic_phase': 'E',
                    'description': 'Markdown - Downtrend begins',
                    'confidence': 0.9,
                    'characteristics': [
                        'Breakdown below TR low',
                        'Volume confirmation',
                        'Downtrend established'
                    ]
                }
            else:
                return {
                    'schematic_phase': 'B',
                    'description': 'Building the Cause - General distribution',
                    'confidence': 0.5,
                    'characteristics': ['Distribution phase in progress']
                }
        
        elif phase.startswith('Markup'):
            return {
                'schematic_phase': 'E',
                'description': 'Markup - Uptrend in progress',
                'confidence': 0.9,
                'characteristics': [
                    'Above TR high',
                    'Uptrend established',
                    'Volume supporting trend'
                ]
            }
        
        elif phase.startswith('Markdown'):
            return {
                'schematic_phase': 'E',
                'description': 'Markdown - Downtrend in progress',
                'confidence': 0.9,
                'characteristics': [
                    'Below TR low',
                    'Downtrend established',
                    'Volume supporting trend'
                ]
            }
        
        else:
            return {
                'schematic_phase': 'Unknown',
                'description': 'Phase not identified',
                'confidence': 0.0,
                'characteristics': []
            }
        
    except Exception as e:
        logger.error(f"Error identifying schematic phase: {e}")
        return {
            'schematic_phase': 'Unknown',
            'description': f'Error: {str(e)}',
            'confidence': 0.0,
            'characteristics': []
        }


def validate_phase_transition(current_phase: str, new_phase: str, 
                              df: pd.DataFrame, tr_low: float, tr_high: float) -> Dict[str, Any]:
    """
    Validate Wyckoff phase transitions (SIMPLIFIED - 4 major transitions only).
    
    Wyckoff phase transitions must follow logical sequence:
    - Accumulation → Markup (requires LPS + SOS + breakout)
    - Distribution → Markdown (requires UT + SOW + breakdown)
    - Markup → Distribution (requires topping pattern)
    - Markdown → Accumulation (requires Spring + Test)
    
    Args:
        current_phase: Current Wyckoff phase
        new_phase: Proposed new phase
        df: DataFrame with OHLCV data
        tr_low: Trading Range low price
        tr_high: Trading Range high price
        
    Returns:
        Dict containing:
        - valid: Whether transition is valid
        - confidence: Transition confidence (0-1)
        - reason: Explanation of validation result
        - suggested_phase: Alternative phase if invalid
        
    Example:
        >>> validation = validate_phase_transition("Accumulation", "Markup", df, 100, 120)
        >>> print(f"Valid: {validation['valid']}")
    """
    try:
        # Define major transitions
        major_transitions = [
            ('Accumulation (Tích lũy)', 'Markup (Tăng giá)'),
            ('Distribution (Phân phối)', 'Markdown (Giảm giá)'),
            ('Markup (Tăng giá)', 'Distribution (Phân phối)'),
            ('Markdown (Giảm giá)', 'Accumulation (Tích lũy)')
        ]
        
        # If not a major transition, accept it
        if (current_phase, new_phase) not in major_transitions:
            return {
                'valid': True,
                'confidence': 0.7,
                'reason': 'Minor transition - no special validation required',
                'suggested_phase': new_phase
            }
        
        confidence = 0.7
        recent_df = df.tail(20)
        current_price = df['close'].iloc[-1]
        
        # Validate Accumulation → Markup
        if current_phase == 'Accumulation (Tích lũy)' and new_phase == 'Markup (Tăng giá)':
            # Check for LPS
            lps_result = detect_last_point_of_support(df, tr_high)
            has_lps = lps_result['detected']
            
            # Check for recent SOS
            has_recent_sos = recent_df['sos_sow'].max() > 0.7
            
            # Check for breakout
            has_breakout = current_price > tr_high * 1.02
            
            if not (has_lps and has_recent_sos and has_breakout):
                return {
                    'valid': False,
                    'confidence': 0.4,
                    'reason': 'Missing LPS, SOS, or breakout for Markup transition',
                    'suggested_phase': 'Accumulation (Tích lũy)'
                }
            
            confidence = 0.9
        
        # Validate Distribution → Markdown
        elif current_phase == 'Distribution (Phân phối)' and new_phase == 'Markdown (Giảm giá)':
            # Check for Upthrust/UTAD
            has_upthrust = recent_df['spring_ut'].max() > 0.7
            
            # Check for recent SOW
            has_recent_sow = recent_df['sos_sow'].max() > 0.7
            
            # Check for breakdown
            has_breakdown = current_price < tr_low * 0.98
            
            if not (has_upthrust and has_recent_sow and has_breakdown):
                return {
                    'valid': False,
                    'confidence': 0.4,
                    'reason': 'Missing Upthrust, SOW, or breakdown for Markdown transition',
                    'suggested_phase': 'Distribution (Phân phối)'
                }
            
            confidence = 0.9
        
        # Validate Markup → Distribution
        elif current_phase == 'Markup (Tăng giá)' and new_phase == 'Distribution (Phân phối)':
            # Check for topping pattern (price near TR high, volume divergence)
            vol_pattern = analyze_volume_pattern(df)
            near_tr_high = current_price > tr_high * 0.95
            
            if not (near_tr_high and vol_pattern['bias'] == 'bearish'):
                return {
                    'valid': False,
                    'confidence': 0.4,
                    'reason': 'Missing topping pattern for Distribution transition',
                    'suggested_phase': 'Markup (Tăng giá)'
                }
            
            confidence = 0.8
        
        # Validate Markdown → Accumulation
        elif current_phase == 'Markdown (Giảm giá)' and new_phase == 'Accumulation (Tích lũy)':
            # Check for Spring + Test
            has_spring = recent_df['spring_ut'].max() > 0.7
            has_test = recent_df['st'].max() > 0.5
            
            if not (has_spring and has_test):
                return {
                    'valid': False,
                    'confidence': 0.4,
                    'reason': 'Missing Spring + Test for Accumulation transition',
                    'suggested_phase': 'Markdown (Giảm giá)'
                }
            
            confidence = 0.8
        
        logger.info(f"Phase transition validated: {current_phase} → {new_phase} (confidence: {confidence:.2f})")
        
        return {
            'valid': True,
            'confidence': confidence,
            'reason': f'Valid transition: {current_phase} → {new_phase}',
            'suggested_phase': new_phase
        }
        
    except Exception as e:
        logger.error(f"Error validating phase transition: {e}")
        return {
            'valid': False,
            'confidence': 0.0,
            'reason': f'Error: {str(e)}',
            'suggested_phase': current_phase
        }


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
