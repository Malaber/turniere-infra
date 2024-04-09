# Turnie.re Infrastructure as Code

## Preparing a server
1. Create a new server with Ubuntu 22.04
2. Login to the server as root
3. Run the following commands:
```bash
useradd --create-home -g users -G sudo dschaedler
mkdir /home/dschaedler/.ssh
echo "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQDQ03FMexzaKK2M6aUX2pE6yBGLR4HFVXSIn9btsihg+9ssl4dErAkCpEVezyveF7rtMX9LvoggNs6hj2/8HSLBxipDhWGzCyAH3qe10A7fOlKZTHOo9ytjv7+SOkO9TWrxx93Lo9n3+ql1zu2S673mncPEfxWyMDOMKzojWAwItwfK+UT5spT+WHnGs6yN9iNfX/JhQYQ1dNMtevea+OCHsR0LCdgAdjghI/CWA9SRYBUATOg84OO5TsJ5XTzGhcPYQb12trCaLuKLngOSXrS6O7YWFhr1AON1wyAoxBKlTYoIfOQ9NzM+aTMNkcXUrWMJzvflDcjX3KBwrJ+bIFt1 dschaedler@glados" > /home/dschaedler/.ssh/authorized_keys
```
4. Setup Server and deploy project files using ansible:
```bash
ansible
