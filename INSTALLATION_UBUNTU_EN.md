# 🐧 Installation Guide for Ubuntu VPS
## (Hostinger, DigitalOcean, AWS, etc.)

> **Complete beginner-friendly guide to install the Colombian Accounting module on an Ubuntu VPS**

---

## 📋 What You Need

Before starting, make sure you have:

- ✅ Ubuntu VPS (18.04, 20.04, 22.04, or later)
- ✅ Root or sudo access
- ✅ At least 4 GB RAM
- ✅ At least 20 GB disk space
- ✅ SSH access to your server

---

## 🚀 Complete Installation (3 Methods)

### Method 1: Automated Installation with Script (Recommended) ⭐

This is the **easiest and fastest** method.

#### Step 1: Connect to your VPS

```bash
# Replace with your server IP and user
ssh root@your_server_ip

# Example:
# ssh root@192.168.1.100
```

#### Step 2: Download and run the installation script

```bash
# Download the script
wget https://raw.githubusercontent.com/agenciaredlab/Redlabprojects/main/install-ubuntu.sh

# Make it executable
chmod +x install-ubuntu.sh

# Run the installer
sudo ./install-ubuntu.sh
```

#### Step 3: Follow the on-screen instructions

The script will ask:
1. Domain or IP (press Enter for local IP)
2. Admin email
3. Admin password

**That's it!** ✨ Odoo with the accounting module will be installed.

---

### Method 2: Docker Installation (Isolated and Easy)

#### Step 1: Install Docker

```bash
# Update the system
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Verify installation
docker --version
docker-compose --version
```

#### Step 2: Create Docker Compose file

```bash
# Create working directory
mkdir -p ~/odoo-colombian
cd ~/odoo-colombian

# Create docker-compose.yml
nano docker-compose.yml
```

Paste this content:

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

Save with `Ctrl+O`, then `Enter`, and exit with `Ctrl+X`.

#### Step 3: Clone the accounting module

```bash
# Clone the module into addons folder
git clone https://github.com/agenciaredlab/Redlabprojects.git addons/l10n_co_accounting_pro
```

#### Step 4: Start Odoo

```bash
# Start containers
docker-compose up -d

# Check logs
docker-compose logs -f odoo
```

#### Step 5: Access Odoo

Open your browser and go to:
```
http://YOUR_SERVER_IP:8069
```

For example: `http://192.168.1.100:8069`

---

### Method 3: Manual Installation (Advanced)

#### Step 1: Install dependencies

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Python and dependencies
sudo apt install -y python3 python3-pip python3-dev python3-venv \
    libxml2-dev libxslt1-dev zlib1g-dev libsasl2-dev \
    libldap2-dev build-essential libssl-dev libffi-dev \
    libmysqlclient-dev libjpeg-dev libpq-dev libjpeg8-dev \
    liblcms2-dev libblas-dev libatlas-base-dev

# Install Node.js
curl -sL https://deb.nodesource.com/setup_16.x | sudo -E bash -
sudo apt install -y nodejs

# Install wkhtmltopdf (for PDF reports)
sudo apt install -y wkhtmltopdf
```

#### Step 2: Install PostgreSQL

```bash
# Install PostgreSQL
sudo apt install -y postgresql postgresql-client

# Create Odoo database user
sudo -u postgres createuser -s odoo

# Set password for odoo user
sudo -u postgres psql
postgres=# ALTER USER odoo WITH PASSWORD 'odoo';
postgres=# \q
```

#### Step 3: Create Odoo user

```bash
# Create system user for Odoo
sudo adduser --system --home=/opt/odoo --group odoo
```

#### Step 4: Install Odoo

```bash
# Download Odoo 17
sudo su - odoo -s /bin/bash
git clone https://www.github.com/odoo/odoo --depth 1 --branch 17.0 /opt/odoo/odoo

# Create virtual environment
python3 -m venv /opt/odoo/venv

# Activate virtual environment
source /opt/odoo/venv/bin/activate

# Install Python requirements
pip3 install wheel
pip3 install -r /opt/odoo/odoo/requirements.txt

exit
```

#### Step 5: Clone accounting module

```bash
# Create custom addons directory
sudo mkdir -p /opt/odoo/custom-addons
sudo chown odoo:odoo /opt/odoo/custom-addons

# Clone the module
sudo -u odoo git clone https://github.com/agenciaredlab/Redlabprojects.git /opt/odoo/custom-addons/l10n_co_accounting_pro
```

#### Step 6: Create Odoo configuration

```bash
# Create config directory
sudo mkdir -p /etc/odoo
sudo chown odoo:odoo /etc/odoo

# Create configuration file
sudo nano /etc/odoo/odoo.conf
```

Paste this content:

```ini
[options]
admin_passwd = admin
db_host = localhost
db_port = 5432
db_user = odoo
db_password = odoo
addons_path = /opt/odoo/odoo/addons,/opt/odoo/custom-addons
logfile = /var/log/odoo/odoo.log
xmlrpc_port = 8069
```

Save and exit.

#### Step 7: Create systemd service

```bash
sudo nano /etc/systemd/system/odoo.service
```

Paste this content:

```ini
[Unit]
Description=Odoo 17
Documentation=https://www.odoo.com
After=network.target postgresql.service

[Service]
Type=simple
User=odoo
Group=odoo
ExecStart=/opt/odoo/venv/bin/python3 /opt/odoo/odoo/odoo-bin -c /etc/odoo/odoo.conf
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Save and exit.

#### Step 8: Start Odoo

```bash
# Create log directory
sudo mkdir -p /var/log/odoo
sudo chown odoo:odoo /var/log/odoo

# Enable and start service
sudo systemctl daemon-reload
sudo systemctl enable odoo
sudo systemctl start odoo

# Check status
sudo systemctl status odoo
```

#### Step 9: Configure firewall

```bash
# Allow Odoo port
sudo ufw allow 8069/tcp
sudo ufw reload
```

#### Step 10: Access Odoo

Open your browser and go to:
```
http://YOUR_SERVER_IP:8069
```

---

## 🎯 Post-Installation Configuration

### Step 1: Create database

1. Go to `http://YOUR_SERVER_IP:8069`
2. Click "Create Database"
3. Fill in:
   - **Master Password**: admin (or your chosen password)
   - **Database Name**: my_company
   - **Email**: admin@mycompany.com
   - **Password**: Choose a strong password
   - **Language**: Spanish / Español
   - **Country**: Colombia
   - **Demo Data**: Uncheck (unless you want sample data)
4. Click "Create Database"

### Step 2: Install the accounting module

1. Log in to Odoo
2. Go to **Apps** (top menu)
3. Click **"Update Apps List"** (three dots menu → Update Apps List)
4. In the search bar, type: **"Colombian Accounting Pro"**
5. Click **"Install"**

Wait a few minutes for installation to complete.

### Step 3: Run the initial setup wizard

1. After installation, the **Initial Setup Wizard** will open automatically
2. Follow these steps:
   - **Company Information**: Enter your company details
   - **DIAN Configuration**: Configure electronic invoicing (optional for now)
   - **Accounting**: Set fiscal year and options
   - **Users**: Create additional users if needed
3. Click **"Next"** on each step
4. Click **"Finish"** when done

**You're ready!** 🎉

---

## 🔧 Common Operations

### View Odoo logs

```bash
# Real-time logs
sudo journalctl -u odoo -f

# or if using the log file
sudo tail -f /var/log/odoo/odoo.log
```

### Restart Odoo

```bash
sudo systemctl restart odoo
```

### Stop Odoo

```bash
sudo systemctl stop odoo
```

### Update the accounting module

```bash
# Navigate to module directory
cd /opt/odoo/custom-addons/l10n_co_accounting_pro

# Pull latest changes
sudo -u odoo git pull

# Restart Odoo
sudo systemctl restart odoo

# In Odoo: Apps → Search "Colombian Accounting Pro" → Update
```

---

## 🌐 Configure Domain (Optional)

### Step 1: Point your domain to your server

In your domain registrar (GoDaddy, Namecheap, etc.), create an A record:

```
Type: A
Name: @
Value: YOUR_SERVER_IP
TTL: 3600
```

### Step 2: Install Nginx

```bash
sudo apt install -y nginx
```

### Step 3: Configure Nginx

```bash
sudo nano /etc/nginx/sites-available/odoo
```

Paste:

```nginx
upstream odoo {
    server 127.0.0.1:8069;
}

server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;

    access_log /var/log/nginx/odoo_access.log;
    error_log /var/log/nginx/odoo_error.log;

    proxy_buffers 16 64k;
    proxy_buffer_size 128k;

    location / {
        proxy_pass http://odoo;
        proxy_redirect off;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location ~* /web/static/ {
        proxy_cache_valid 200 90m;
        proxy_buffering on;
        expires 864000;
        proxy_pass http://odoo;
    }
}
```

Replace `yourdomain.com` with your actual domain.

```bash
# Enable site
sudo ln -s /etc/nginx/sites-available/odoo /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### Step 4: Install SSL (HTTPS)

```bash
# Install Certbot
sudo apt install -y certbot python3-certbot-nginx

# Get SSL certificate
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com

# Auto-renew test
sudo certbot renew --dry-run
```

Now access Odoo at: `https://yourdomain.com`

---

## 🆘 Troubleshooting

### Odoo won't start

```bash
# Check logs for errors
sudo journalctl -u odoo -n 50

# Check if port 8069 is in use
sudo lsof -i :8069

# Check PostgreSQL
sudo systemctl status postgresql
```

### Can't access from browser

```bash
# Check firewall
sudo ufw status

# Allow port 8069
sudo ufw allow 8069/tcp

# Check if Odoo is listening
sudo netstat -tlnp | grep 8069
```

### Module not appearing in Apps

```bash
# Update apps list from command line
sudo -u odoo /opt/odoo/venv/bin/python3 /opt/odoo/odoo/odoo-bin -c /etc/odoo/odoo.conf -d your_database --update all --stop-after-init
```

---

## 📞 Support

Need help?

- 📖 Check [FAQ_EN.md](FAQ_EN.md)
- 🐛 Report issues on [GitHub](https://github.com/agenciaredlab/Redlabprojects/issues)
- 📧 Email: soporte@redlab.com

---

**Made with ❤️ for Colombian businesses**
