# 🪟 Installation Guide for Windows 10/11
## Colombian Accounting Pro for Odoo

> **Complete beginner-friendly guide to install Odoo with the Colombian Accounting module on Windows**

---

## 📋 What You Need

- ✅ Windows 10 or 11 (64-bit)
- ✅ Administrator access
- ✅ At least 8 GB RAM
- ✅ At least 10 GB free disk space
- ✅ Internet connection

---

## 🚀 Installation (2 Methods)

### Method 1: All-in-One Installer (Easiest) ⭐

This is the **fastest and easiest** way for beginners.

#### Step 1: Download Odoo for Windows

1. Go to: https://www.odoo.com/page/download
2. Click **"Windows"**
3. Choose **Odoo 17.0** Community version
4. Download the `.exe` installer (about 500 MB)

#### Step 2: Install Odoo

1. Double-click the downloaded `.exe` file
2. Click **"Yes"** when Windows asks for permission
3. Follow the installation wizard:
   - Click **"Next"**
   - Accept the license → **"I Agree"**
   - Select installation folder (default is fine)
   - Click **"Install"**
4. Wait for installation (5-10 minutes)
5. Uncheck **"Start Odoo"** for now → Click **"Finish"**

#### Step 3: Download the Accounting Module

1. Go to: https://github.com/agenciaredlab/Redlabprojects
2. Click the green **"Code"** button
3. Click **"Download ZIP"**
4. Save the file to your Downloads folder

#### Step 4: Extract the Module

1. Go to your Downloads folder
2. Right-click **"Redlabprojects-main.zip"**
3. Click **"Extract All..."**
4. Click **"Extract"**

#### Step 5: Copy Module to Odoo

1. Open File Explorer
2. Go to: `C:\Program Files\Odoo 17.0\server\odoo\addons`
3. Create a new folder called `custom`
4. Copy the extracted `l10n_co_accounting_pro` folder into the `custom` folder

   Your path should be:
   ```
   C:\Program Files\Odoo 17.0\server\odoo\addons\custom\l10n_co_accounting_pro
   ```

#### Step 6: Update Odoo Configuration

1. Open File Explorer
2. Go to: `C:\Program Files\Odoo 17.0\server`
3. Right-click `odoo.conf` → Open with **Notepad**
4. Find the line that says `addons_path = `
5. At the end of that line, add `,C:\Program Files\Odoo 17.0\server\odoo\addons\custom`

   Example:
   ```ini
   addons_path = C:\Program Files\Odoo 17.0\server\odoo\addons,C:\Program Files\Odoo 17.0\server\odoo\addons\custom
   ```

6. Save the file (Ctrl+S)

#### Step 7: Start Odoo

1. Search for **"Odoo"** in Windows Start Menu
2. Click **"Start Odoo"**
3. Wait 30 seconds for Odoo to start

#### Step 8: Access Odoo

1. Open your web browser (Chrome, Edge, Firefox)
2. Go to: `http://localhost:8069`
3. You should see the Odoo database creation page

#### Step 9: Create Database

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

#### Step 10: Install the Accounting Module

1. Click on **"Apps"** in the top menu
2. In the search box, type: **"Update Apps List"** and press Enter (or look for three dots menu → Update Apps List)
3. Type in search: **"Colombian Accounting"**
4. Click **"Install"** on the **"Colombian Accounting Pro"** module
5. Wait 2-3 minutes for installation

**Done!** 🎉 You can now start using the system.

---

### Method 2: Docker Desktop (Isolated Installation)

#### Step 1: Install Docker Desktop

1. Go to: https://www.docker.com/products/docker-desktop
2. Click **"Download for Windows"**
3. Run the installer
4. Follow the wizard (default options are fine)
5. Restart your computer when prompted

#### Step 2: Enable WSL 2 (if asked)

1. Docker might ask you to enable WSL 2
2. Follow the link Docker provides
3. Install WSL 2 and Ubuntu
4. Restart your computer

#### Step 3: Create Project Folder

1. Open File Explorer
2. Go to your Documents folder
3. Create a new folder called `odoo-accounting`
4. Open this folder

#### Step 4: Create Docker Files

1. Inside `odoo-accounting` folder, right-click → New → Text Document
2. Name it `docker-compose.yml` (remove the .txt extension)
3. Right-click the file → Open with → Notepad
4. Paste this content:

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

volumes:
  odoo-web-data:
  odoo-db-data:
```

5. Save and close

#### Step 5: Download the Module

1. Go to: https://github.com/agenciaredlab/Redlabprojects
2. Click **"Code"** → **"Download ZIP"**
3. Extract the ZIP
4. Copy the `l10n_co_accounting_pro` folder
5. Paste it in your `odoo-accounting\addons\` folder

   Create the `addons` folder if it doesn't exist.

#### Step 6: Start Docker

1. Open **Command Prompt** (search in Start Menu)
2. Navigate to your project:
   ```cmd
   cd Documents\odoo-accounting
   ```
3. Start Odoo:
   ```cmd
   docker-compose up -d
   ```
4. Wait 2-3 minutes

#### Step 7: Access Odoo

1. Open browser
2. Go to: `http://localhost:8069`
3. Create database and install module (same as Method 1, Steps 9-10)

---

## 🔧 Common Operations

### Start Odoo (Method 1)

1. Search **"Odoo"** in Start Menu
2. Click **"Start Odoo"**

### Stop Odoo (Method 1)

1. Search **"Odoo"** in Start Menu
2. Click **"Stop Odoo"**

### Start Odoo (Method 2 - Docker)

```cmd
cd Documents\odoo-accounting
docker-compose start
```

### Stop Odoo (Method 2 - Docker)

```cmd
cd Documents\odoo-accounting
docker-compose stop
```

### View Logs (Method 2 - Docker)

```cmd
cd Documents\odoo-accounting
docker-compose logs -f odoo
```

---

## 🆘 Troubleshooting

### "Port 8069 is already in use"

**Solution**:
1. Open Task Manager (Ctrl+Shift+Esc)
2. Find "Odoo" or "PostgreSQL"
3. Right-click → End Task
4. Try again

### "Cannot connect to database"

**Solution**:
1. Make sure PostgreSQL service is running:
   - Search "Services" in Start Menu
   - Find "postgresql-x64-XX"
   - Right-click → Start

### Module doesn't appear in Apps

**Solution**:
1. Go to Apps
2. Click the three dots menu
3. Click "Update Apps List"
4. Search again

### Odoo won't start

**Solution**:
1. Check if PostgreSQL is running (Services)
2. Check Windows Firewall settings
3. Try restarting your computer

---

## 📞 Need Help?

- 📖 [Complete FAQ](FAQ_EN.md)
- 🐛 [Report Issues](https://github.com/agenciaredlab/Redlabprojects/issues)
- 📧 Email: soporte@redlab.com

---

**Made with ❤️ for Colombian businesses**
