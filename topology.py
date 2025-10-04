import argparse
from mininet.topo import Topo
from mininet.net import Mininet
from mininet.cli import CLI
from mininet.link import TCLink
from mininet.node import OVSBridge
from mininet.term import makeTerms

# Colores ANSI
YELLOW = "\033[93m"
GREEN = "\033[92m"
RESET = "\033[0m"


class CustomTopo(Topo):
    def build(self, n_clients=3):
        s1 = self.addSwitch('s1', cls=OVSBridge)
        hs = self.addHost('hs', ip='10.0.0.254/24')
        self.addLink(hs, s1, loss=20)

        for i in range(1, n_clients + 1):
            hi = self.addHost(f'h{i}', ip=f'10.0.0.{i}/24')
            self.addLink(hi, s1)


def show_network_info(net):
    """Muestra interfaces y qdisc de hosts y switch"""
    print(f"\n{YELLOW}{'#' * 62}{RESET}")
    print(f"{YELLOW}============= Configuración de interfaces e IPs =============={RESET}")
    for h in net.hosts:
        print(f"\n[{h.name}] ifconfig:")
        print(h.cmd("ifconfig"))

    print(f"\n{YELLOW}{'#' * 62}{RESET}")
    print(f"{YELLOW}=============== Configuración de qdisc (colas) ==============={RESET}")
    for h in net.hosts:
        for intf in h.intfList():
            print(f"\n[{h.name}] {intf}:")
            print(h.cmd(f"tc qdisc show dev {intf}"))

    s1 = net.get('s1')
    for intf in s1.intfList():
        print(f"\n[s1] {intf}:")
        print(s1.cmd(f"tc qdisc show dev {intf}"))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Custom Mininet topology")
    parser.add_argument("--clients", type=int, default=3, help="Número de clientes")
    parser.add_argument("--info", action="store_true", help="Mostrar configuración detallada")
    args = parser.parse_args()

    net = Mininet(
        topo=CustomTopo(n_clients=args.clients),
        link=TCLink,
        controller=None,
        autoSetMacs=True,
        autoStaticArp=True
    )
    net.start()

    hs = net.get('hs')
    #hs.cmd('tc qdisc replace dev hs-eth0 root netem loss 10%')

    if args.info:
        show_network_info(net)

    print(f"\n{GREEN}Topología levantada con éxito{RESET}\n")

    makeTerms(net.hosts)
    
    CLI(net)
    net.stop()
