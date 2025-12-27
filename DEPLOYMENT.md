# Deployment Guide - Streamlit Cloud

This guide will help you deploy the Channel Analyzer app to Streamlit Cloud to get a public, shareable link.

## Prerequisites

1. **GitHub Account** - You need a GitHub account (free)
2. **Streamlit Cloud Account** - Sign up at https://share.streamlit.io/ (free, uses GitHub OAuth)
3. **Git Repository** - Your code needs to be in a GitHub repository

## Step 1: Prepare Your Code

Your code should already be ready! Make sure you have:
- ✅ `app.py` (main application file)
- ✅ `requirements.txt` (Python dependencies)
- ✅ `.streamlit/config.toml` (optional theme configuration)

## Step 2: Create a GitHub Repository

1. Go to https://github.com/new
2. Create a new repository (e.g., `channel-analyzer-web`)
3. **DO NOT** initialize with README, .gitignore, or license (if you already have files)
4. Click "Create repository"

## Step 3: Upload Your Code to GitHub

### Option A: Using GitHub Desktop or Git CLI

If you have Git installed:

```bash
cd "C:\Users\khush\OneDrive\Desktop\Scanner pro"
git init
git add app.py requirements.txt .streamlit/config.toml .gitignore
git commit -m "Initial commit: Channel Analyzer Streamlit app"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
git push -u origin main
```

### Option B: Using GitHub Web Interface

1. Go to your new repository on GitHub
2. Click "uploading an existing file"
3. Upload these files:
   - `app.py`
   - `requirements.txt`
   - `.streamlit/config.toml` (create the `.streamlit` folder first, then upload config.toml inside it)
   - `.gitignore`
4. Commit the files

## Step 4: Deploy to Streamlit Cloud

1. **Go to Streamlit Cloud**: https://share.streamlit.io/
2. **Sign in** with your GitHub account (OAuth)
3. **Click "New app"**
4. **Fill in the details**:
   - **Repository**: Select your repository (`YOUR_USERNAME/YOUR_REPO_NAME`)
   - **Branch**: `main` (or `master` if you used that)
   - **Main file path**: `app.py`
   - **App URL** (optional): Choose a custom subdomain like `channel-analyzer` (will be `channel-analyzer.streamlit.app`)
5. **Click "Deploy!"**

## Step 5: Wait for Deployment

- Streamlit Cloud will automatically:
  - Install dependencies from `requirements.txt`
  - Run your `app.py`
  - Make it available at your public URL
- This usually takes 1-2 minutes
- You'll see build logs in real-time

## Step 6: Access Your Public App

Once deployed, you'll get a public URL like:
```
https://YOUR-APP-NAME.streamlit.app
```

You can:
- ✅ Share this link with anyone
- ✅ Access it from any device
- ✅ No installation required for users

## Updating Your App

To update your deployed app:

1. Make changes to your code locally
2. Commit and push to GitHub:
   ```bash
   git add .
   git commit -m "Update: description of changes"
   git push
   ```
3. Streamlit Cloud will **automatically redeploy** your app (usually within 1-2 minutes)

## Important Notes

### File Storage
- The `history/` folder is ignored by git (see `.gitignore`)
- Snapshots are stored per-session on Streamlit Cloud
- Data is not persisted between deployments (session-based)

### Resource Limits (Free Tier)
- ✅ Unlimited public apps
- ✅ 1GB RAM per app
- ✅ Unlimited usage
- ✅ Automatic HTTPS

### Troubleshooting

**App won't deploy?**
- Check that `requirements.txt` has all dependencies
- Verify `app.py` is in the root of your repository
- Check the build logs in Streamlit Cloud dashboard

**App crashes?**
- Check the logs in Streamlit Cloud
- Ensure all imports are in `requirements.txt`
- Test locally first with `streamlit run app.py`

**Dependencies not installing?**
- Make sure version numbers in `requirements.txt` are compatible
- Check Streamlit Cloud logs for specific errors

## Support

- **Streamlit Cloud Docs**: https://docs.streamlit.io/streamlit-community-cloud
- **Streamlit Forum**: https://discuss.streamlit.io/

---

**Your app is now live! 🚀**

