# 🍎 Installation Guide for macOS
## Colombian Accounting Pro for Odoo

> **Complete beginner-friendly guide to install Odoo with the Colombian Accounting module on Mac**

---

## 📋 What You Need

- ✅ macOS 10.14 (Mojave) or later
- ✅ Administrator access
- ✅ At least 8 GB RAM
- ✅ At least 10 GB free disk space
- ✅ Internet connection

---

## 🚀 Installation (2 Methods)

### Method 1: Docker Desktop (Recommended) ⭐

This is the **easiest and most reliable** method for Mac.

#### Step 1: Install Homebrew (if not installed)

1. Open **Terminal** (Applications → Utilities → Terminal)
2. Paste this command and press Enter:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

3. Enter your Mac password when asked
4. Wait for installation (5-10 minutes)

#### Step 2: Install Docker Desktop

```bash
# Install Docker Desktop using Homebrew
brew install --cask docker

# Or download manually from: https://www.docker.com/products/docker-desktop
```

1. Open **Docker** from Applications
2. Click **"Open"** if macOS asks for confirmation
3. Follow the setup wizard
4. Wait for Docker to start (you'll see a whale icon in the menu bar)

#### Step 3: Create Project Folder

```bash
# Create a folder for the project
mkdir -p ~/odoo-accounting
cd ~/odoo-accounting
```

#### Step 4: Create Docker Compose File

```bash
# Create the configuration file
nano docker-compose.yml
```

Paste this content (Cmd+V):

```yaml
version: '3.8'

services:
  db:
    image: postgres:14
    environment:
      - POSTGRES_DB=postgres
      - POSTGRES_USER=odoo
      - POSTGRES_PASSWORD=odoo
    volumes:
      - odoo-db-data:/var/lib/postgresql/data
    restart: always

  odoo:
    image: odoo:17.0
    depends_on:
      - db
    ports:
      - "8069:8069"
    environment:
      - HOST=db
      - USER=odoo
      - PASSWORD=odoo
    volumes:
      - odoo-web-data:/var/lib/odoo
      - ./addons:/mnt/extra-addons
    restart: always

volumes:
  odoo-web-data:
  odoo-db-data:
```

Press `Ctrl+O` to save, then `Enter`, then `Ctrl+X` to exit.

#### Step 5: Download the Accounting Module

```bash
# Clone the module
git clone https://github.com/agenciaredlab/Redlabprojects.git addons/l10n_co_accounting_pro
```

If you don't have git installed:
```bash
brew install git
```

Or download manually:
1. Go to: https://github.com/agenciaredlab/Redlabprojects
2. Click **"Code"** → **"Download ZIP"**
3. Extract and move `l10n_co_accounting_pro` folder to `~/odoo-accounting/addons/`

#### Step 6: Start Odoo

```bash
# Make sure you're in the project folder
cd ~/odoo-accounting

# Start Odoo
docker-compose up -d

# Check if it's running
docker-compose ps
```

You should see two containers running: `odoo` and `db`.

#### Step 7: Access Odoo

1. Open Safari, Chrome, or Firefox
2. Go to: `http://localhost:8069`
3. You should see the Odoo database creation page

#### Step 8: Create Database

1. Fill in the form:
   - **Master Password**: admin (save this!)
   - **Database Name**: my_company
   - **Email**: your.email@example.com
   - **Password**: Choose a strong password
   - **Language**: Spanish / Español
   - **Country**: Colombia
2. Uncheck **"Demo data"**
3. Click **"Create Database"**
4. Wait 2-5 minutes

#### Step 9: Install the Accounting Module

1. Click on **"Apps"** in the top menu
2. Click the three dots menu → **"Update Apps List"**
3. In search, type: **"Colombian Accounting"**
4. Click **"Install"** on **"Colombian Accounting Pro"**
5. Wait 2-3 minutes

**Done!** 🎉

---

### Method 2: Manual Installation (Advanced)

For users who prefer a native installation.

#### Step 1: Install Prerequisites

```bash
# Install Homebrew (if not done)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install Python 3
brew install python@3.11

# Install PostgreSQL
brew install postgresql@14

# Install Node.js
brew install node

# Install wkhtmltopdf (for PDF reports)
brew install --cask wkhtmltopdf

# Install required libraries
brew install libxml2 libxslt
```

#### Step 2: Start PostgreSQL

```bash
# Start PostgreSQL service
brew services start postgresql@14

# Create Odoo database user
createuser -s odoo

# Set password
psql postgres
postgres=# ALTER USER odoo WITH PASSWORD 'odoo';
postgres=# \q
```

#### Step 3: Download Odoo

```bash
# Create installation directory
mkdir -p ~/odoo
cd ~/odoo

# Clone Odoo 17
git clone https://www.github.com/odoo/odoo --depth 1 --branch 17.0 ~/odoo/odoo

# Create virtual environment
python3 -m venv ~/odoo/venv

# Activate virtual environment
source ~/odoo/venv/bin/activate

# Install Odoo dependencies
pip3 install wheel
pip3 install -r ~/odoo/odoo/requirements.txt
```

#### Step 4: Download Accounting Module

```bash
# Create custom addons folder
mkdir -p ~/odoo/custom-addons

# Clone the module
git clone https://github.com/agenciaredlab/Redlabprojects.git ~/odoo/custom-addons/l10n_co_accounting_pro
```

#### Step 5: Create Configuration File

```bash
# Create config directory
mkdir -p ~/odoo/config

# Create configuration file
nano ~/odoo/config/odoo.conf
```

Paste:

```ini
[options]
admin_passwd = admin
db_host = localhost
db_port = 5432
db_user = odoo
db_password = odoo
addons_path = ~/odoo/odoo/addons,~/odoo/custom-addons
logfile = ~/odoo/odoo.log
xmlrpc_port = 8069
```

Save (Ctrl+O, Enter, Ctrl+X).

#### Step 6: Start Odoo

```bash
# Activate virtual environment
source ~/odoo/venv/bin/activate

# Start Odoo
~/odoo/venv/bin/python3 ~/odoo/odoo/odoo-bin -c ~/odoo/config/odoo.conf
```

Leave this Terminal window open (Odoo is running here).

#### Step 7: Access Odoo

Open another Terminal window and access: `http://localhost:8069`

Then follow Steps 8-9 from Method 1.

---

## 🔧 Common Operations

### Start Odoo (Method 1 - Docker)

```bash
cd ~/odoo-accounting
docker-compose start
```

### Stop Odoo (Method 1 - Docker)

```bash
cd ~/odoo-accounting
docker-compose stop
```

### View Logs (Method 1 - Docker)

```bash
cd ~/odoo-accounting
docker-compose logs -f odoo
```

### Start Odoo (Method 2 - Manual)

```bash
source ~/odoo/venv/bin/activate
~/odoo/venv/bin/python3 ~/odoo/odoo/odoo-bin -c ~/odoo/config/odoo.conf
```

### Update Module

```bash
# For Docker method
cd ~/odoo-accounting/addons/l10n_co_accounting_pro
git pull
docker-compose restart odoo

# For Manual method
cd ~/odoo/custom-addons/l10n_co_accounting_pro
git pull
# Restart Odoo (Ctrl+C in the Odoo terminal, then start again)
```

---

## 🔄 Auto-Start Odoo on Mac Startup (Optional)

### For Docker Method

Docker Desktop can be configured to start on login:
1. Open Docker Desktop
2. Go to Preferences (gear icon)
3. Check "Start Docker Desktop when you log in"
4. Your containers with `restart: always` will start automatically

### For Manual Method

Create a launch agent:

```bash
# Create launch agents directory
mkdir -p ~/Library/LaunchAgents

# Create launch agent file
nano ~/Library/LaunchAgents/com.odoo.server.plist
```

Paste:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.odoo.server</string>
    <key>ProgramArguments</key>
    <array>
        <string>/Users/YOUR_USERNAME/odoo/venv/bin/python3</string>
        <string>/Users/YOUR_USERNAME/odoo/odoo/odoo-bin</string>
        <string>-c</string>
        <string>/Users/YOUR_USERNAME/odoo/config/odoo.conf</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
</dict>
</plist>
```

Replace `YOUR_USERNAME` with your actual macOS username.

```bash
# Load the agent
launchctl load ~/Library/LaunchAgents/com.odoo.server.plist

# To stop auto-start:
# launchctl unload ~/Library/LaunchAgents/com.odoo.server.plist
```

---

## 🆘 Troubleshooting

### "Port 8069 is already in use"

```bash
# Find what's using the port
lsof -i :8069

# Kill the process (replace PID with the actual number)
kill -9 PID
```

### Docker won't start

1. Restart Docker Desktop
2. Make sure you have at least 4 GB RAM allocated to Docker
   - Docker Desktop → Preferences → Resources
3. Check if Virtualization is enabled in BIOS

### "Cannot connect to database"

```bash
# Check if PostgreSQL is running (Docker method)
docker-compose ps

# Check if PostgreSQL is running (Manual method)
brew services list
brew services restart postgresql@14
```

### Module doesn't appear

```bash
# For Docker
docker-compose restart odoo

# Then in Odoo: Apps → Update Apps List → Search again
```

### Permission errors

```bash
# Fix permissions
chmod -R 755 ~/odoo-accounting/addons
```

---

## 📞 Need Help?

- 📖 [Complete FAQ](FAQ_EN.md)
- 🐛 [Report Issues](https://github.com/agenciaredlab/Redlabprojects/issues)
- 📧 Email: soporte@redlab.com

---

## 💡 Tips for Mac Users

1. **Use Docker Desktop**: It's the most reliable method for Mac
2. **Allocate enough resources**: Give Docker at least 4 GB RAM
3. **Keep Docker updated**: Update Docker Desktop regularly
4. **Use Safari or Chrome**: Best compatibility with Odoo
5. **Backup your data**: Use Time Machine to backup your Docker volumes

---

**Made with ❤️ for Colombian businesses**
