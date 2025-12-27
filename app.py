# Channel Analyzer — Luxury (Streamlit Web Version)
# Converted from PySide6 desktop application
#
# Requirements:
#   pip install streamlit pandas openpyxl reportlab
#
# Run:
#   streamlit run app.py

import os
import json
import re
from pathlib import Path
from datetime import datetime
from io import StringIO

import pandas as pd
import numpy as np
import streamlit as st

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
except Exception:
    canvas = None

# ---------------------------
# Page Configuration
# ---------------------------
st.set_page_config(
    page_title="Channel Analyzer — Luxury",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Apply custom CSS for dark theme
st.markdown("""
<style>
    .main {
        background-color: #0b0f14;
    }
    .stDataFrame {
        background-color: #081218;
    }
    .stTextInput > div > div > input {
        background-color: #071018;
        color: #e6eef6;
        border: 1px solid #16313f;
    }
    .stTextArea > div > div > textarea {
        background-color: #071018;
        color: #e6eef6;
        border: 1px solid #16313f;
    }
    h1, h2, h3 {
        color: #eaeef2;
    }
    .stButton > button {
        background: linear-gradient(90deg, #2ab7ca, #0d8fa6);
        color: #021014;
        font-weight: bold;
        border-radius: 10px;
        padding: 12px;
    }
    .stButton > button:hover {
        background: linear-gradient(90deg, #36d0e0, #12a2a0);
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------
# Constants
# ---------------------------
BRACKETS = [
    (0, 10, "Low volume channels (0–10)"),
    (11, 30, "Moderate volume channels (11–30)"),
    (31, 100, "Growth volume channels (31–100)"),
    (101, 500, "High volume channels (101–500)"),
    (501, 10**12, "Very high volume channels (501+)")
]

# ---------------------------
# Session State Initialization
# ---------------------------
if 'parsed_df' not in st.session_state:
    st.session_state.parsed_df = pd.DataFrame()
    st.session_state.last_results = pd.DataFrame()
    st.session_state.global_strategy = None
    st.session_state.bracket_strategies = {}
    st.session_state.single_channel_strategies = {}
    st.session_state.raw_text = ""
    st.session_state.warnings = []

# ---------------------------
# Core Functions (Unchanged from original)
# ---------------------------
rx_x = re.compile(r'([0-9]+(?:\.[0-9]+)?)x', re.I)
rx_percent = re.compile(r'([0-9]+(?:\.[0-9]+)?)\s*%')
rx_integer_only = re.compile(r'^\d+$')

def parse_raw_text_to_df(text: str):
    """
    Robust parser for messy channel stats.
    Auto-detects number ordering (Wins/Losses/Calls vs Calls/Wins/Losses).
    Skips junk lines like 'L', 'list', 'calls'.
    """
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    n = len(lines)
    i = 0
    parsed = []
    warnings = []

    import re
    rx_x = re.compile(r'^\d+(\.\d+)?x$', re.IGNORECASE)   # ROI like 4.56x
    rx_percent = re.compile(r'^\d+(\.\d+)?%$')            # Percent
    rx_number = re.compile(r'^\d+(\.\d+)?$')              # Numbers like 2, 2.00

    def safe_float(s, default=0.0):
        try:
            return float(s)
        except:
            return default

    def find_name_before(idx):
        j = idx - 1
        while j >= 0:
            s = lines[j].strip()
            if not s:
                j -= 1; continue
            low = s.lower()
            if low in ('telegram', 'calls', 'list', 'l'):
                j -= 1; continue
            if rx_x.match(s) or rx_percent.match(s) or rx_number.match(s):
                j -= 1; continue
            code = None
            if j - 1 >= 0:
                prev = lines[j-1].strip()
                if prev and len(prev) <= 3 and prev.lower() not in ('list','l','calls') \
                   and not rx_number.match(prev) and not rx_percent.match(prev) and not rx_x.match(prev):
                    code = prev
            return s, code, j
        return None, None, None

    while i < n:
        ln = lines[i]
        if rx_number.match(ln):
            nums = []
            t = i
            while t < n and len(nums) < 4 and rx_number.match(lines[t]):
                nums.append(safe_float(lines[t]))
                t += 1
            if len(nums) >= 3:
                name, code, _ = find_name_before(i)
                roi = None
                if i-1 >= 0 and rx_x.match(lines[i-1]):
                    roi = safe_float(lines[i-1].lower().replace('x',''))

                # Auto-detect ordering
                wins = losses = calls = rugs = 0

                # If the last number >= sum(first two), it's probably "wins, losses, calls"
                if int(nums[2]) >= int(nums[0]) + int(nums[1]):
                    wins   = int(nums[0])
                    losses = int(nums[1])
                    calls  = int(nums[2])
                    if len(nums) > 3:
                        rugs = int(nums[3])
                else:
                    # Fallback: assume "calls, wins, losses"
                    calls  = int(nums[0])
                    wins   = int(nums[1]) if len(nums) > 1 else 0
                    losses = int(nums[2]) if len(nums) > 2 else 0
                    if len(nums) > 3:
                        rugs = int(nums[3])

                # detect winrate
                winrate = None
                if t < n and rx_percent.match(lines[t]):
                    winrate = safe_float(lines[t].replace('%',''))
                else:
                    winrate = (wins/calls*100) if calls > 0 else 0.0

                parsed.append(dict(
                    name=name or "UNKNOWN",
                    code=code or "",
                    highest_roi=roi if roi is not None else 0.0,
                    calls=calls,
                    wins=wins,
                    losses=losses,
                    rugs=rugs,
                    winrate=round(winrate,2)
                ))
                i = t
                continue
        i += 1

    if not parsed:
        df = pd.DataFrame(columns=['name','code','highest_roi','calls','wins','losses','rugs','winrate'])
        return df, warnings

    df = pd.DataFrame(parsed)
    return df, warnings

def pnl_for_single_call(I, win_pct, loss_pct, fee_per_txn, slippage_pct, outcome='win'):
    """
    Compute net profit for a single call given:
      - I: investment per call (USD)
      - win_pct: e.g. 75 means +75% gain on price (multiplier = 1 + win_pct/100)
      - loss_pct: e.g. 30 means -30% loss on price (multiplier = 1 - loss_pct/100)
      - fee_per_txn: applied at buy and at sell (USD)
      - slippage_pct: applied at buy and at sell (percent)
    Returns: profit (USD), positive or negative
    """
    buy_fee = fee_per_txn
    sell_fee = fee_per_txn
    S = slippage_pct / 100.0

    # amount allocated into asset after buy fee & buy slippage
    invested_after_buy = max(I - buy_fee, 0.0) * (1.0 - S)

    if outcome == 'win':
        M = 1.0 + (win_pct / 100.0)
    else:
        M = max(0.0, 1.0 - (loss_pct / 100.0))
    value_after_move = invested_after_buy * M

    # after sell slippage
    after_sell_slip = value_after_move * (1.0 - S)

    net_after_sell = after_sell_slip - sell_fee

    profit = net_after_sell - I
    return profit

def apply_strategy_to_df(df, strategy, channel_strat_map=None, bracket_strat_map=None):
    """
    Apply strategy to each row in df.
      - strategy: global strategy dict used as default
      - channel_strat_map: dict mapping channel name -> strategy
      - bracket_strat_map: dict mapping bracket label -> strategy
    Returns DataFrame with a 'pnl' column (float).
    """
    results = []
    for idx, row in df.iterrows():
        name = row['name']
        calls = int(row['calls'])
        wins = int(row['wins'])
        losses = int(row['losses'])
        rugs = int(row.get('rugs', 0))
        winrate = float(row.get('winrate', 0.0))

        # resolve which strategy to use
        strat = strategy or {}
        if channel_strat_map and name in channel_strat_map:
            strat = channel_strat_map[name]
        else:
            # find bracket label for this channel
            br_label = None
            if 'calls' in row:
                c = int(row['calls'])
                if c <= 10: br_label = "Low volume channels (0–10)"
                elif c <= 30: br_label = "Moderate volume channels (11–30)"
                elif c <= 100: br_label = "Growth volume channels (31–100)"
                elif c <= 500: br_label = "High volume channels (101–500)"
                else: br_label = "Very high volume channels (501+)"
            if bracket_strat_map and br_label and br_label in bracket_strat_map:
                strat = bracket_strat_map[br_label]

        I = float(strat.get('investment_per_call', 0.0))
        win_pct = float(strat.get('win_pct', 0.0))
        loss_pct = float(strat.get('loss_pct', 0.0))
        fee = float(strat.get('fee_per_txn', 0.0))
        slip = float(strat.get('slippage_pct', 0.0))

        # per-call profit for winners and losers
        profit_win = pnl_for_single_call(I, win_pct, loss_pct, fee, slip, outcome='win')
        profit_loss = pnl_for_single_call(I, win_pct, loss_pct, fee, slip, outcome='loss')
        # rugs: assume total loss of invested amount plus buy fee applied
        rug_loss = 0.0
        if rugs > 0:
            rug_loss = rugs * (-(I) - fee)

        total_pnl = wins * profit_win + losses * profit_loss + rug_loss

        results.append({
            **row.to_dict(),
            'pnl': float(total_pnl),
            'per_win_pnl': float(profit_win),
            'per_loss_pnl': float(profit_loss)
        })
    return pd.DataFrame(results)

# ---------------------------
# Helper Functions
# ---------------------------
def ensure_history_folder():
    Path('history').mkdir(exist_ok=True)

def save_snapshot_json(df, raw_text, label=None):
    ensure_history_folder()
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    meta = {'created_at': ts, 'label': label or f"run_{ts}", 'rows': len(df)}
    data = {'meta': meta, 'raw_text': raw_text, 'rows': df.to_dict(orient='records')}
    filename = Path('history') / f"snapshot_{ts}.json"
    with open(filename, 'w', encoding='utf8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return str(filename)

def list_snapshots():
    ensure_history_folder()
    files = sorted(Path('history').glob('snapshot_*.json'), reverse=True)
    return [str(f) for f in files]

def load_snapshot(path):
    with open(path, 'r', encoding='utf8') as f:
        data = json.load(f)
    rows = data.get('rows', [])
    df = pd.DataFrame(rows)
    return df, data.get('raw_text',''), data.get('meta',{})

# ---------------------------
# Tab 1: Channel Import & Analysis
# ---------------------------
def render_tab_import():
    st.header("📥 Channel Import & Analysis")
    
    # Create two columns: left (input) and right (output)
    col_left, col_right = st.columns([1, 2])
    
    with col_left:
        st.subheader("Input")
        
        # Text area for pasting raw channel text
        raw_text = st.text_area(
            "Paste raw channel text here:",
            value=st.session_state.raw_text,
            height=300,
            placeholder="Paste raw channel text (supports emojis, chinese, etc.) ...",
            key="text_input_area"
        )
        
        # Update session state
        st.session_state.raw_text = raw_text
        
        # Buttons row
        btn_col1, btn_col2 = st.columns(2)
        
        with btn_col1:
            analyze_btn = st.button("🔍 Analyze", type="primary", use_container_width=True)
            load_btn = st.button("📁 Load File", use_container_width=True)
        
        with btn_col2:
            clear_btn = st.button("🔄 Clear", use_container_width=True)
            snapshot_btn = st.button("💾 Save Snapshot", use_container_width=True)
        
        # File uploader
        uploaded_file = st.file_uploader(
            "Or upload a file:",
            type=['txt', 'csv'],
            help="Upload a text or CSV file containing channel data"
        )
        
        # Handle file upload
        if uploaded_file is not None:
            try:
                # Read file content
                content = uploaded_file.read().decode('utf-8', errors='ignore')
                st.session_state.raw_text = content
                st.success(f"✅ Loaded file: {uploaded_file.name}")
                # Note: File content is now in session state, user can click Analyze
            except Exception as e:
                st.error(f"Error reading file: {e}")
        
        # Search box
        st.subheader("Search")
        search_query = st.text_input(
            "Search analyzed channels...",
            key="search_input",
            placeholder="Type to filter channels..."
        )
        
        # Handle button clicks
        if analyze_btn:
            if not st.session_state.raw_text.strip():
                st.warning("⚠️ Please paste or load raw data first")
            else:
                with st.spinner("Analyzing channel data..."):
                    df, warnings = parse_raw_text_to_df(st.session_state.raw_text)
                    st.session_state.parsed_df = df.copy()
                    st.session_state.warnings = warnings
                    
                    if not st.session_state.parsed_df.empty:
                        st.success(f"✅ Parsed {len(st.session_state.parsed_df)} channels")
                    else:
                        st.error("❌ No channels parsed. Please check your input format.")
        
        if clear_btn:
            st.session_state.raw_text = ""
            st.session_state.parsed_df = pd.DataFrame()
            st.session_state.last_results = pd.DataFrame()
            st.session_state.warnings = []
            st.rerun()
        
        if snapshot_btn:
            if st.session_state.parsed_df.empty:
                st.warning("⚠️ No parsed data to save")
            else:
                # Simple snapshot save (can enhance with dialog later)
                label = f"snapshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                path = save_snapshot_json(
                    st.session_state.parsed_df,
                    st.session_state.raw_text,
                    label=label
                )
                st.success(f"✅ Snapshot saved: {os.path.basename(path)}")
    
    with col_right:
        st.subheader("Analyzed View")
        
        # Filter dataframe based on search
        display_df = st.session_state.parsed_df.copy()
        if not display_df.empty and search_query:
            display_df = display_df[
                display_df['name'].str.lower().str.contains(search_query.lower(), na=False)
            ]
        
        # Display columns (excluding 'source' and 'rugs' from UI view)
        if not display_df.empty:
            display_cols = [c for c in ['name','highest_roi','calls','wins','losses','winrate'] 
                          if c in display_df.columns]
            display_df = display_df[display_cols].copy()
            
            # Format winrate column
            if 'winrate' in display_df.columns:
                display_df['winrate'] = display_df['winrate'].astype(float).round(2)
            
            # Display table with styling
            st.dataframe(
                display_df,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "name": st.column_config.TextColumn("Channel Name", width="large"),
                    "highest_roi": st.column_config.NumberColumn("Highest ROI", format="%.2fx"),
                    "calls": st.column_config.NumberColumn("Calls", format="%d"),
                    "wins": st.column_config.NumberColumn("Wins", format="%d"),
                    "losses": st.column_config.NumberColumn("Losses", format="%d"),
                    "winrate": st.column_config.NumberColumn("Win Rate (%)", format="%.2f%%")
                }
            )
            
            st.info(f"📊 Showing {len(display_df)} of {len(st.session_state.parsed_df)} channels")
        else:
            st.info("👈 Paste or load channel data to begin analysis")
        
        # Messages / Warnings
        st.subheader("Messages / Warnings")
        if st.session_state.warnings:
            with st.expander("View Warnings", expanded=False):
                for warning in st.session_state.warnings:
                    st.warning(warning)
        else:
            st.text("No warnings")

# ---------------------------
# Tab 2: Buckets
# ---------------------------
def render_tab_buckets():
    if st.session_state.parsed_df.empty:
        st.info("👈 Import and analyze data first (Tab 1)")
        return
    
    # Initialize bucket sort in session state
    if 'bucket_sort' not in st.session_state:
        st.session_state.bucket_sort = 'Win Rate (high→low)'
    
    # Sort dropdown
    sort_options = ['Win Rate (high→low)', 'Win Rate (low→high)', 'Calls (high→low)', 'Calls (low→high)']
    st.session_state.bucket_sort = st.selectbox(
        "Sort by:",
        options=sort_options,
        index=sort_options.index(st.session_state.bucket_sort) if st.session_state.bucket_sort in sort_options else 0
    )
    
    # Get sort mode
    sort_mode = sort_options.index(st.session_state.bucket_sort)
    
    # Process each bracket
    df = st.session_state.parsed_df.copy()
    for lo, hi, label in BRACKETS:
        with st.expander(label, expanded=True):
            # Filter by bracket
            bucket_df = df[(df['calls'] >= lo) & (df['calls'] <= hi)].copy()
            
            if bucket_df.empty:
                st.info("No channels in this bracket")
                # Show empty totals
                col1, col2, col3, col4, col5 = st.columns(5)
                with col1:
                    st.metric("Total Channels", 0)
                with col2:
                    st.metric("Total Calls", 0)
                with col3:
                    st.metric("Total Wins", 0)
                with col4:
                    st.metric("Total Losses", 0)
                with col5:
                    st.metric("Total Winrate (%)", "0.0%")
                continue
            
            # Sort based on mode
            if sort_mode == 0:
                bucket_df = bucket_df.sort_values('winrate', ascending=False)
            elif sort_mode == 1:
                bucket_df = bucket_df.sort_values('winrate', ascending=True)
            elif sort_mode == 2:
                bucket_df = bucket_df.sort_values('calls', ascending=False)
            else:  # sort_mode == 3
                bucket_df = bucket_df.sort_values('calls', ascending=True)
            
            # Display table
            display_cols = [c for c in ['name', 'highest_roi', 'calls', 'wins', 'losses', 'winrate'] if c in bucket_df.columns]
            display_df = bucket_df[display_cols].copy()
            
            st.dataframe(
                display_df.reset_index(drop=True),
                use_container_width=True,
                hide_index=True,
                column_config={
                    'highest_roi': st.column_config.NumberColumn('Highest ROI', format="%.2fx"),
                    'winrate': st.column_config.NumberColumn('Winrate', format="%.2f%%")
                }
            )
            
            # Calculate totals
            total_calls = int(bucket_df['calls'].sum())
            channels = int(bucket_df.shape[0])
            total_wins = int(bucket_df['wins'].sum())
            total_losses = int(bucket_df['losses'].sum())
            total_winrate = round((total_wins / total_calls) * 100.0, 2) if total_calls > 0 else 0.0
            
            # Display totals
            st.markdown("---")
            col1, col2, col3, col4, col5 = st.columns(5)
            with col1:
                st.metric("Total Channels", channels)
            with col2:
                st.metric("Total Calls", total_calls)
            with col3:
                st.metric("Total Wins", total_wins)
            with col4:
                st.metric("Total Losses", total_losses)
            with col5:
                st.metric("Total Winrate (%)", f"{total_winrate:.2f}%")

# ---------------------------
# Tab 3: Strategy & Calculator
# ---------------------------
def render_tab_strategy():
    if st.session_state.parsed_df.empty:
        st.info("👈 Import and analyze data first (Tab 1)")
        return
    
    st.header("Strategy Calculator")
    
    # Initialize strategy inputs in session state
    if 'strategy_invest' not in st.session_state:
        st.session_state.strategy_invest = 100.0
        st.session_state.strategy_win_pct = 75.0
        st.session_state.strategy_loss_pct = 30.0
        st.session_state.strategy_fee = 0.6
        st.session_state.strategy_slippage = 3.0
        st.session_state.strategy_apply_target = "All channels"
        st.session_state.strategy_bracket = None
        st.session_state.strategy_channel = None
    
    # Strategy inputs (no form - update session state directly)
    st.session_state.strategy_invest = st.number_input(
        "Investment per call ($):",
        min_value=0.0,
        max_value=1e9,
        value=st.session_state.strategy_invest,
        step=1.0,
        format="%.2f",
        key="strat_invest"
    )
    
    st.session_state.strategy_win_pct = st.number_input(
        "Winning call gain (%):",
        min_value=0.0,
        max_value=10000.0,
        value=st.session_state.strategy_win_pct,
        step=0.1,
        format="%.1f",
        key="strat_win_pct"
    )
    
    st.session_state.strategy_loss_pct = st.number_input(
        "Losing call loss (%):",
        min_value=0.0,
        max_value=100.0,
        value=st.session_state.strategy_loss_pct,
        step=0.1,
        format="%.1f",
        key="strat_loss_pct"
    )
    
    st.session_state.strategy_fee = st.number_input(
        "Fee per transaction (buy or sell) ($):",
        min_value=0.0,
        max_value=1e6,
        value=st.session_state.strategy_fee,
        step=0.1,
        format="%.2f",
        key="strat_fee"
    )
    
    st.session_state.strategy_slippage = st.number_input(
        "Slippage (% per leg):",
        min_value=0.0,
        max_value=100.0,
        value=st.session_state.strategy_slippage,
        step=0.1,
        format="%.1f",
        key="strat_slippage"
    )
    
    # Apply target
    st.session_state.strategy_apply_target = st.radio(
        "Apply to:",
        options=["All channels", "Per-bracket", "Single channel"],
        index=["All channels", "Per-bracket", "Single channel"].index(st.session_state.strategy_apply_target) if st.session_state.strategy_apply_target in ["All channels", "Per-bracket", "Single channel"] else 0,
        key="strat_apply_target"
    )
    
    # Conditional dropdowns
    if st.session_state.strategy_apply_target == "Per-bracket":
        bracket_labels = [lbl for (_, _, lbl) in BRACKETS]
        if st.session_state.strategy_bracket not in bracket_labels:
            st.session_state.strategy_bracket = bracket_labels[0] if bracket_labels else None
        st.session_state.strategy_bracket = st.selectbox(
            "Bracket:", 
            options=bracket_labels, 
            index=bracket_labels.index(st.session_state.strategy_bracket) if st.session_state.strategy_bracket in bracket_labels else 0,
            key="strat_bracket"
        )
    
    elif st.session_state.strategy_apply_target == "Single channel":
        channel_names = sorted(st.session_state.parsed_df['name'].unique().tolist())
        if not channel_names:
            st.warning("No channels available")
        else:
            if st.session_state.strategy_channel not in channel_names:
                st.session_state.strategy_channel = channel_names[0] if channel_names else None
            st.session_state.strategy_channel = st.selectbox(
                "Channel:", 
                options=channel_names, 
                index=channel_names.index(st.session_state.strategy_channel) if st.session_state.strategy_channel in channel_names else 0,
                key="strat_channel"
            )
    
    # Build strategy dict (format expected by apply_strategy_to_df)
    strategy = {
        'investment_per_call': st.session_state.strategy_invest,
        'win_pct': st.session_state.strategy_win_pct,  # Percentage value (e.g., 75.0 for 75%)
        'loss_pct': st.session_state.strategy_loss_pct,  # Percentage value (e.g., 30.0 for 30%)
        'fee_per_txn': st.session_state.strategy_fee,
        'slippage_pct': st.session_state.strategy_slippage  # Percentage value (e.g., 3.0 for 3%)
    }
    
    # Preview calculation
    invest = strategy['investment_per_call']
    win_pct = strategy['win_pct']
    loss_pct = strategy['loss_pct']
    fee = strategy['fee_per_txn']
    slippage = strategy['slippage_pct']
    
    per_win_pnl = pnl_for_single_call(invest, win_pct, loss_pct, fee, slippage, outcome='win')
    per_loss_pnl = pnl_for_single_call(invest, win_pct, loss_pct, fee, slippage, outcome='loss')
    
    st.info(f"**Preview:** Per-win PnL: ${per_win_pnl:.2f} | Per-loss PnL: ${per_loss_pnl:.2f}")
    
    # Action buttons
    col1, col2 = st.columns(2)
    with col1:
        if st.button("💾 Save strategy", use_container_width=True, key="btn_save_strategy"):
            if st.session_state.strategy_apply_target == "All channels":
                st.session_state.global_strategy = strategy
                st.success(f"✅ Saved global strategy")
            elif st.session_state.strategy_apply_target == "Per-bracket":
                st.session_state.bracket_strategies[st.session_state.strategy_bracket] = strategy
                st.success(f"✅ Saved strategy for bracket: {st.session_state.strategy_bracket}")
            else:  # Single channel
                st.session_state.single_channel_strategies[st.session_state.strategy_channel] = strategy
                st.success(f"✅ Saved strategy for channel: {st.session_state.strategy_channel}")
    
    with col2:
        if st.button("▶️ Run strategy now", use_container_width=True, key="btn_run_strategy"):
            # Apply strategy
            base_strat = st.session_state.global_strategy if st.session_state.global_strategy else strategy
            channel_map = st.session_state.single_channel_strategies.copy()
            bracket_map = st.session_state.bracket_strategies.copy()
            
            res_df = apply_strategy_to_df(
                st.session_state.parsed_df,
                base_strat,
                channel_strat_map=channel_map,
                bracket_strat_map=bracket_map
            )
            
            st.session_state.last_results = res_df
            st.success(f"✅ Strategy applied! Results available in Results tab.")

# ---------------------------
# Tab 4: Results
# ---------------------------
def render_tab_results():
    if st.session_state.last_results.empty:
        st.info("👈 Run a strategy first (Tab 3)")
        return
    
    # Search box
    search_term = st.text_input("Search channel in results...", placeholder="Type to filter...")
    
    # Filter results
    results_df = st.session_state.last_results.copy()
    if search_term:
        results_df = results_df[results_df['name'].str.lower().str.contains(search_term.lower(), na=False)]
    
    # Display results table (same columns as original)
    display_cols = [c for c in ['name', 'calls', 'wins', 'losses', 'winrate', 'pnl'] if c in results_df.columns]
    display_df = results_df[display_cols].copy()
    
    st.dataframe(
        display_df.reset_index(drop=True),
        use_container_width=True,
        hide_index=True,
        column_config={
            'pnl': st.column_config.NumberColumn('PnL', format="$%.2f"),
            'winrate': st.column_config.NumberColumn('Winrate', format="%.2f%%")
        }
    )
    
    # PnL by bracket
    st.subheader("PnL Summary by Bracket")
    
    bracket_pnl = {}
    total_pnl = 0.0
    
    for lo, hi, label in BRACKETS:
        bracket_channels = st.session_state.parsed_df[(st.session_state.parsed_df['calls'] >= lo) & (st.session_state.parsed_df['calls'] <= hi)]['name'].tolist()
        bracket_results = results_df[results_df['name'].isin(bracket_channels)]
        bracket_total = bracket_results['pnl'].sum() if 'pnl' in bracket_results.columns else 0.0
        bracket_pnl[label] = bracket_total
        total_pnl += bracket_total
    
    # Display bracket PnL
    cols = st.columns(len(BRACKETS))
    for i, (lo, hi, label) in enumerate(BRACKETS):
        with cols[i]:
            st.metric(label, f"${bracket_pnl[label]:,.0f}")
    
    # Total PNL
    st.markdown("---")
    st.metric("**TOTAL PNL**", f"${total_pnl:,.0f}", delta=None)
    
    # Export buttons
    st.subheader("Export Results")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        from io import BytesIO
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            results_df.to_excel(writer, index=False, sheet_name='Results')
        output.seek(0)
        st.download_button(
            label="📊 Export Excel",
            data=output.getvalue(),
            file_name=f"results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )
    
    with col2:
        csv_data = results_df.to_csv(index=False)
        st.download_button(
            label="📄 Export CSV",
            data=csv_data,
            file_name=f"results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            use_container_width=True
        )
    
    with col3:
        if canvas:
            st.info("📑 PDF export coming soon...")
        else:
            st.info("📑 PDF export requires reportlab")

# ---------------------------
# Tab 5: History
# ---------------------------
def render_tab_history():
    st.header("📚 Snapshots")
    
    # Get list of snapshots (returns file paths)
    snapshot_paths = list_snapshots()
    
    if not snapshot_paths:
        st.info("No snapshots found. Save a snapshot from Tab 1 to get started.")
        return
    
    # Build snapshot info list
    snapshot_info_list = []
    for path_str in snapshot_paths:
        path = Path(path_str)
        try:
            # Try to load metadata
            df, raw_text, meta = load_snapshot(path_str)
            filename = path.name
            timestamp = meta.get('created_at', path.stem.replace('snapshot_', '').replace('_', ' '))
            size = path.stat().st_size if path.exists() else 0
            snapshot_info_list.append({
                'path': path_str,
                'filename': filename,
                'timestamp': timestamp,
                'size': size,
                'rows': meta.get('rows', len(df) if not df.empty else 0)
            })
        except Exception as e:
            # Fallback if we can't load
            filename = path.name
            timestamp = path.stem.replace('snapshot_', '').replace('_', ' ')
            size = path.stat().st_size if path.exists() else 0
            snapshot_info_list.append({
                'path': path_str,
                'filename': filename,
                'timestamp': timestamp,
                'size': size,
                'rows': 0
            })
    
    # Display snapshot selector
    snapshot_options = {f"{s['filename']} ({s['timestamp']})": s['path'] for s in snapshot_info_list}
    if snapshot_options:
        selected_display = st.selectbox(
            "Select snapshot to load:",
            options=list(snapshot_options.keys())
        )
        selected_path = snapshot_options[selected_display]
        selected_info = next((s for s in snapshot_info_list if s['path'] == selected_path), None)
    else:
        selected_display = None
        selected_path = None
        selected_info = None
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 Refresh List", use_container_width=True):
            st.rerun()
    
    with col2:
        if selected_path and st.button("🗑️ Delete Selected", use_container_width=True):
            try:
                path = Path(selected_path)
                if path.exists():
                    path.unlink()
                    st.success(f"✅ Deleted: {Path(selected_path).name}")
                    st.rerun()
            except Exception as e:
                st.error(f"Error deleting snapshot: {e}")
    
    # Load button
    if selected_path and st.button("📂 Load Selected Snapshot", use_container_width=True, type="primary"):
        try:
            df, raw_text, meta = load_snapshot(selected_path)
            if not df.empty:
                st.session_state.parsed_df = df
            if raw_text:
                st.session_state.raw_text = raw_text
            st.session_state.warnings = []  # Clear warnings on load
            st.success(f"✅ Loaded snapshot: {Path(selected_path).name}")
            st.info("💡 Switch to Tab 1 to view the loaded data")
        except Exception as e:
            st.error(f"Error loading snapshot: {e}")
    
    # Display snapshot info
    if selected_info:
        st.markdown("---")
        st.markdown(f"**File:** {selected_info['filename']}")
        st.markdown(f"**Timestamp:** {selected_info['timestamp']}")
        st.markdown(f"**Size:** {selected_info['size']:,} bytes")
        if selected_info['rows'] > 0:
            st.markdown(f"**Channels:** {selected_info['rows']}")

# ---------------------------
# Main App
# ---------------------------
def main():
    st.title("📊 Channel Analyzer — Luxury")
    st.markdown("---")
    
    # Create tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📥 Import & Analysis",
        "📊 Buckets",
        "⚙️ Strategy & Calculator",
        "📈 Results",
        "📚 History"
    ])
    
    with tab1:
        render_tab_import()
    
    with tab2:
        render_tab_buckets()
    
    with tab3:
        render_tab_strategy()
    
    with tab4:
        render_tab_results()
    
    with tab5:
        render_tab_history()

if __name__ == "__main__":
    main()

