# Flask LOFO - VPS Deployment Guide

## Quick Overview
- **Application**: Flask web app (Lost & Found system)
- **Web Server**: Nginx (reverse proxy)
- **App Server**: Gunicorn
- **Database**: MySQL
- **SSL**: Let's Encrypt (free)

---

## Step 1: VPS Setup (Ubuntu 20.04+ / Debian 11+)

### Initial Server Configuration
```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install dependencies
sudo apt install -y python3 python3-venv python3-pip nginx mysql-server certbot python3-certbot-nginx curl git

# Create application user
sudo useradd -m -s /bin/bash yourusername
sudo su - yourusername
```

---

## Step 2: Setup Your Domain & DNS

1. **Point your domain to VPS**:
   - Go to your domain registrar (GoDaddy, Namecheap, etc.)
   - Update DNS A record to your VPS IP address
   - Wait 5-30 minutes for DNS propagation

2. **Verify DNS**:
```bash
nslookup yourdomain.com
# Should show your VPS IP
```

---

## Step 3: Clone & Setup Application

```bash
# Clone your project (use git)
cd /home/yourusername
git clone https://github.com/yourusername/your-repo.git flask_lofo
cd flask_lofo

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install Python dependencies
pip install --upgrade pip
pip install -r requirements.txt
pip install gunicorn
```

---

## Step 4: Database Setup

```bash
# Connect to MySQL
mysql -u root -p

# Create database and user
CREATE DATABASE lostfound;
CREATE USER 'flask_user'@'localhost' IDENTIFIED BY 'your-secure-password-here';
GRANT ALL PRIVILEGES ON lostfound.* TO 'flask_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;

# Initialize database
source db_init.sql
```

---

## Step 5: Configure Environment

```bash
# Copy and edit .env file
cp .env.production .env

# Edit with your values
nano .env
```

**Important values to update**:
- `SECRET_KEY`: Generate with `python -c "import secrets; print(secrets.token_hex(32))"`
- `DB_PASSWORD`: Your MySQL password
- `MAIL_USERNAME` & `MAIL_PASSWORD`: Gmail or email service credentials
- `ADMIN_PASSWORD`: Your admin panel password

---

## Step 6: Setup Gunicorn

```bash
# Test Gunicorn
gunicorn --bind 127.0.0.1:8000 --workers 4 app:app

# If it works, press Ctrl+C to stop

# Create systemd service
sudo nano /etc/systemd/system/flask_lofo.service
```

**Copy content from `systemd_service.txt` file** (adjust paths to your username)

```bash
# Enable and start service
sudo systemctl daemon-reload
sudo systemctl start flask_lofo
sudo systemctl enable flask_lofo

# Check status
sudo systemctl status flask_lofo
```

---

## Step 7: Setup Nginx

```bash
# Remove default config
sudo rm /etc/nginx/sites-enabled/default

# Create new config
sudo nano /etc/nginx/sites-available/yourdomain.com
```

**Copy content from `nginx.conf` file** (replace yourdomain.com and yourusername with your actual values)

```bash
# Enable the site
sudo ln -s /etc/nginx/sites-available/yourdomain.com /etc/nginx/sites-enabled/

# Test Nginx config
sudo nginx -t

# Restart Nginx
sudo systemctl restart nginx
```

---

## Step 8: Setup SSL Certificate (Let's Encrypt)

```bash
# Get free SSL certificate
sudo certbot certonly --nginx -d yourdomain.com -d www.yourdomain.com

# Follow the prompts to verify domain ownership
# Certificate will be saved to: /etc/letsencrypt/live/yourdomain.com/

# Auto-renewal (check if enabled)
sudo systemctl status certbot.timer
```

---

## Step 9: Create Log Directories

```bash
# For Gunicorn logs
sudo mkdir -p /var/log/gunicorn
sudo chown yourusername:yourusername /var/log/gunicorn

# For Nginx (should exist, but verify)
sudo mkdir -p /var/log/nginx
```

---

## Step 10: Upload Folder Permissions

```bash
cd /home/yourusername/flask_lofo
chmod -R 755 static/
chmod -R 777 static/uploads/
```

---

## Step 11: Verify Everything Works

```bash
# Check Flask app
sudo systemctl status flask_lofo

# Check Nginx
sudo systemctl status nginx

# Check MySQL
sudo systemctl status mysql

# Visit your domain
# https://yourdomain.com
```

---

## Useful Commands for Management

```bash
# View application logs
sudo tail -f /var/log/gunicorn/error.log
sudo tail -f /var/log/gunicorn/access.log

# View Nginx logs
sudo tail -f /var/log/nginx/error.log
sudo tail -f /var/log/nginx/access.log

# Restart application (after code updates)
cd /home/yourusername/flask_lofo
git pull
source venv/bin/activate
pip install -r requirements.txt
sudo systemctl restart flask_lofo

# Check if ports are listening
sudo netstat -tlnp | grep -E ':(80|443|8000|3306)'

# Test MySQL connection
mysql -u flask_user -p lostfound -e "SELECT 1;"
```

---

## Firewall Setup (UFW)

```bash
sudo ufw enable
sudo ufw allow ssh
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 3306/tcp  # MySQL (only if remote access needed)
sudo ufw status
```

---

## Troubleshooting

### 502 Bad Gateway
```bash
# Check if Gunicorn is running
sudo systemctl status flask_lofo

# Check logs
sudo tail -f /var/log/gunicorn/error.log

# Restart services
sudo systemctl restart flask_lofo
sudo systemctl restart nginx
```

### Database Connection Error
```bash
# Test MySQL connection
mysql -u flask_user -p lostfound
# Enter password from .env

# Check if MySQL is running
sudo systemctl status mysql
```

### SSL Certificate Issues
```bash
# Renew certificate manually
sudo certbot renew

# Force renewal if expiring soon
sudo certbot renew --force-renewal
```

### Permission Denied on Uploads
```bash
# Fix upload folder permissions
sudo chown -R yourusername:yourusername /home/yourusername/flask_lofo
chmod -R 755 /home/yourusername/flask_lofo/static
chmod -R 777 /home/yourusername/flask_lofo/static/uploads
```

---

## Security Best Practices

1. ✅ Update regularly: `sudo apt update && sudo apt upgrade -y`
2. ✅ Use strong passwords for admin and database
3. ✅ Enable UFW firewall
4. ✅ Use environment variables for sensitive data
5. ✅ Keep Python packages updated
6. ✅ Set `FLASK_DEBUG=False` in production
7. ✅ Use HTTPS only (done via Let's Encrypt)
8. ✅ Regular backups of database and uploads folder

---

## Backup Strategy

```bash
# Database backup
mysqldump -u flask_user -p lostfound > lostfound_backup.sql

# Upload folder backup
tar -czf uploads_backup.tar.gz /home/yourusername/flask_lofo/static/uploads

# Schedule daily backups (crontab)
crontab -e
# Add: 0 2 * * * mysqldump -u flask_user -p lostfound > /backups/lostfound_$(date +\%Y\%m\%d).sql
```

---

## Support & Next Steps

- Monitor your app: Use `sudo systemctl status flask_lofo`
- Check logs regularly for errors
- Scale up: Add more Gunicorn workers if needed
- Cache: Consider adding Redis for session management
- Monitor: Use tools like Uptime Robot for monitoring

Good luck with your deployment! 🚀
