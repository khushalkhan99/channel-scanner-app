# Channel Analyzer — Luxury (Web Version)

A web-based application for analyzing Telegram crypto channel performance, converted from PySide6 desktop app to Streamlit.

## Features

- 📥 **Import & Analysis**: Paste or upload channel data, parse and analyze
- 📊 **Buckets**: Organize channels by volume brackets with customizable sorting
- ⚙️ **Strategy Calculator**: Configure trading strategies (investment, fees, slippage)
- 📈 **Results**: View PnL calculations and export data (Excel, CSV)
- 📚 **History**: Save and load snapshots of your analyses

## Quick Start

### Local Development

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run the app:
```bash
streamlit run app.py
```

3. Open your browser to `http://localhost:8501`

## Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for detailed Streamlit Cloud deployment instructions.

## Requirements

- Python 3.8+
- See `requirements.txt` for Python dependencies

## Project Structure

```
.
├── app.py                  # Main Streamlit application
├── requirements.txt        # Python dependencies
├── .streamlit/
│   └── config.toml        # Streamlit configuration
├── DEPLOYMENT.md          # Deployment guide
└── README.md              # This file
```

## License

This project is converted from a PySide6 desktop application.

