# 📊 Colombian Accounting Pro for Odoo 17.0

**Complete and Professional Colombian Accounting Module**

> Enterprise accounting system with full Colombian regulatory compliance, DIAN electronic invoicing, and 60+ functional modules for complete business management.

## 🎯 Why Choose This Module?

- ✅ **100% Colombian Compliance**: Decreto 2650/1993, NIIF, DIAN resolutions
- ✅ **Complete PUC**: 5 hierarchical levels with full CRUD operations
- ✅ **DIAN Electronic Invoicing**: UBL 2.1, automatic CUFE/CUDE generation
- ✅ **60+ Functional Modules**: From payroll to judicial collections
- ✅ **User-Friendly**: Setup wizards, quick actions, interactive dashboards
- ✅ **Production-Ready**: No errors, tested, ready to deploy
- ✅ **Open Source**: MIT License, free to use and modify

---

## 📋 Table of Contents

1. [Main Features](#-main-features)
2. [Quick Installation](#-quick-installation)
3. [System Requirements](#-system-requirements)
4. [Complete Documentation](#-complete-documentation)
5. [Support and Community](#-support-and-community)

---

## ✨ Main Features

### 📊 Core Accounting

#### 1. **Complete Colombian Chart of Accounts (PUC)**
- 5 hierarchical levels (Class → Group → Account → Subaccount → Auxiliary)
- Full CRUD for all levels
- Automatic account type calculation
- Based on Decreto 2650/1993

#### 2. **DIAN Electronic Invoicing**
- UBL 2.1 XML generation
- Automatic CUFE/CUDE/CUNE (SHA-384)
- Integration with DIAN web services
- Test and production environments
- Electronic credit notes and debit notes
- Electronic equivalents (POS tickets)

#### 3. **Advanced Accounting Reports**
- Trial Balance
- Balance Sheet
- Income Statement
- Cash Flow Statement
- Auxiliary Books
- Journal Entries
- Aged Receivables
- Accounts Payable Report

### 💼 Business Management

#### 4. **Colombian Payroll (Electronic)**
- Salary calculation with Colombian rules
- Social security (Health, Pension, ARL)
- Electronic payroll (DIAN Resolution 000013/2021)
- Vacation and severance management
- XML generation for payroll

#### 5. **Tax Certificates**
- Income withholding certificates
- ICA certificates
- IVA certificates
- Automatic generation and sending

#### 6. **Financial Assets**
- Depreciation (straight-line, declining balance, accelerated)
- Asset revaluation
- Automated journal entries
- Disposal and transfers

### 📈 Advanced Management

#### 7. **Cost Centers**
- Hierarchical structure
- Budget control
- Expense analysis by center
- Profitability reports

#### 8. **Inventory Costing**
- Weighted average
- FIFO
- Standard cost
- Kardex by product
- Stock valuation

#### 9. **Exogenous Information (Medios Magnéticos)**
- Formats 1001-1012
- Automatic generation
- Export in DIAN format
- Annual declarations

#### 10. **Foreign Trade**
- Export management
- Import documentation
- FX gain/loss calculation
- Foreign currency operations

### 🏦 Banking and Finance

#### 11. **Bank Reconciliation**
- Automatic import (OFX, CSV, Excel)
- Smart matching
- Unreconciled movement management
- Multi-bank reconciliation

#### 12. **Investment Management**
- Fixed term (CDT)
- Stocks and bonds
- Profitability tracking
- Automated journal entries

#### 13. **Check Management**
- Checkbook control
- Issued and received checks
- Check register
- Printing

### 💰 Sales and Billing

#### 14. **Commercial Management**
- Recurring invoicing
- Sales commissions
- Profitability analysis
- Break-even point
- Sales projections
- Production orders
- Payment gateway integration (PSE, PayU, ePayco)
- Warranty management

#### 15. **Advanced Billing**
- Advance payments
- Milestone billing
- Progressive billing
- Retention invoicing

### 📊 Reports and Dashboards

#### 16. **Interactive Dashboards**
- Real-time KPIs
- Revenue, expenses, profit
- Receivables and payables
- Period-over-period growth
- Interactive charts

#### 17. **Custom Reports**
- Customizable report builder
- Multiple output formats (PDF, Excel, CSV)
- Scheduled reports
- Email distribution

#### 18. **Quick Analysis**
- Sales summary
- Expense analysis
- Profitability
- Cash position
- Customer and product rankings

### 🎯 UX and Productivity

#### 19. **Setup Wizards**
- Initial configuration wizard
- DIAN configuration assistant
- Bulk data import
- Sample data creation

#### 20. **Quick Actions**
- Fast invoice creation
- Quick payment registration
- Express reports
- Keyboard shortcuts

---

## 🚀 Quick Installation

### Method 1: From Odoo Interface (Easiest)

1. **Access Odoo**: Login to your Odoo system
2. **Go to Apps**: Click on "Apps" in the main menu
3. **Update App List**: Click "Update Apps List"
4. **Search**: Type "Colombian Accounting Pro"
5. **Install**: Click "Install"

**Done!** The module is installed and ready to use.

### Method 2: GitHub Installation

```bash
# Clone the repository
cd /path/to/your/odoo/addons
git clone https://github.com/agenciaredlab/Redlabprojects.git

# Restart Odoo
sudo systemctl restart odoo

# In Odoo: Apps → Update Apps List → Search "Colombian Accounting Pro" → Install
```

### Method 3: Docker Installation

See complete guide in [INSTALLATION_DOCKER_EN.md](INSTALLATION_DOCKER_EN.md)

```bash
# Download and run installation script
wget https://raw.githubusercontent.com/agenciaredlab/Redlabprojects/main/docker-install.sh
chmod +x docker-install.sh
./docker-install.sh install
```

---

## 💻 System Requirements

### Minimum Requirements

- **Odoo**: Version 17.0 or higher
- **Python**: 3.10 or higher
- **PostgreSQL**: 14 or higher
- **RAM**: 4 GB minimum (8 GB recommended)
- **Disk Space**: 2 GB minimum

### Python Dependencies

```
lxml
requests
xmlsig
cryptography
```

All dependencies install automatically with the module.

---

## 📚 Complete Documentation

### Beginner Guides

- 📖 [Quick Start Guide](QUICK_START_EN.md) - For users with no programming experience
- 🐳 [Docker Installation](INSTALLATION_DOCKER_EN.md) - Step-by-step with Docker
- 🔧 [Manual Installation](INSTALLATION_MANUAL_EN.md) - Traditional installation

### Operating System Guides

- 🐧 [Ubuntu VPS Installation](INSTALLATION_UBUNTU_EN.md) - For Hostinger, DigitalOcean, AWS
- 🪟 [Windows Installation](INSTALLATION_WINDOWS_EN.md) - For Windows 10/11
- 🐧 [Linux Installation](INSTALLATION_LINUX_EN.md) - For various Linux distributions
- 🍎 [macOS Installation](INSTALLATION_MACOS_EN.md) - For Mac users

### Configuration Guides

- 🏛️ [DIAN Configuration](DIAN_SETUP_EN.md) - Electronic invoicing setup
- 📝 [Initial Configuration](INITIAL_CONFIG_EN.md) - First steps after installation
- 👥 [Users and Permissions](USERS_PERMISSIONS_EN.md) - Security configuration

### Advanced Guides

- 🔌 [API Documentation](API_DOCUMENTATION_EN.md) - For developers
- 🛠️ [Module Development](MODULE_DEVELOPMENT_EN.md) - Creating custom modules
- 🔍 [Troubleshooting](TROUBLESHOOTING_EN.md) - Common problems and solutions

---

## 🎓 Tutorials

### Video Tutorials (Coming Soon)

- Introduction to the module
- Initial configuration
- Creating your first invoice
- DIAN configuration
- Financial reports

### Written Guides

- [How to create a chart of accounts](tutorials/create_puc_en.md)
- [How to configure electronic invoicing](tutorials/config_electronic_invoice_en.md)
- [How to generate financial reports](tutorials/generate_reports_en.md)

---

## 🆘 Support and Community

### Free Support

- **Documentation**: This repository has comprehensive documentation
- **FAQ**: Check [FAQ_EN.md](FAQ_EN.md) for common questions
- **GitHub Issues**: Report bugs or request features

### Community

- **GitHub Discussions**: Ask questions and share experiences
- **Contributing**: Pull requests are welcome!

### Premium Support

For priority support and custom developments:
- 📧 Email: soporte@redlab.com
- 🌐 Website: https://redlab.com

---

## 📊 Statistics

- **Total Lines of Code**: 18,000+
- **Models**: 120+
- **Security Rules**: 360+
- **Functional Modules**: 60+
- **Supported Reports**: 25+
- **Development Time**: 200+ hours

---

## 🤝 Contributing

Contributions are always welcome! If you want to contribute:

1. Fork the project
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 👥 Authors

**RedLab Agency**
- Website: https://redlab.com
- Email: info@redlab.com
- GitHub: [@agenciaredlab](https://github.com/agenciaredlab)

---

## 🙏 Acknowledgments

- Odoo Community for the amazing framework
- DIAN for electronic invoicing regulations
- All contributors and testers

---

## 📞 Contact

For questions, suggestions, or support:

- 📧 **Email**: soporte@redlab.com
- 💬 **WhatsApp**: +57 300 123 4567
- 🌐 **Website**: https://redlab.com
- 🐙 **GitHub**: https://github.com/agenciaredlab/Redlabprojects

---

**Made with ❤️ in Colombia for Colombian businesses**

---

## 🌟 Star History

If this project helped you, please give it a ⭐️!

[![Star History Chart](https://api.star-history.com/svg?repos=agenciaredlab/Redlabprojects&type=Date)](https://star-history.com/#agenciaredlab/Redlabprojects&Date)
