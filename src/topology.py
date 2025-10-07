import argparse
from mininet.topo import Topo
from mininet.net import Mininet
from mininet.cli import CLI
from mininet.link import TCLink
from mininet.node import OVSBridge
from mininet.term import makeTerms

YELLOW = "\033[93m"
GREEN = "\033[92m"
RESET = "\033[0m"


class CustomTopo(Topo):
    def build(self, n_clients=3):
        """Builds a simple star topology with one switch,"""
        """one server, and N clients."""
        s1 = self.addSwitch("s1", cls=OVSBridge)
        hs = self.addHost("hs", ip="10.0.0.254/24")
        self.addLink(hs, s1, loss=10)

        for i in range(1, n_clients + 1):
            hi = self.addHost(f"h{i}", ip=f"10.0.0.{i}/24")
            self.addLink(hi, s1)


def show_network_info(net):
    """Displays network interface and queue (qdisc)"""
    """configuration for all nodes."""
    print(f"\n{YELLOW}{'#' * 62}{RESET}")
    print(f"{YELLOW}======== Interface and IP Configuration ========={RESET}")
    for h in net.hosts:
        print(f"\n[{h.name}] ifconfig:")
        print(h.cmd("ifconfig"))

    print(f"\n{YELLOW}{'#' * 62}{RESET}")
    print(f"{YELLOW}========== Qdisc (Queue) Configuration =========={RESET}")
    for h in net.hosts:
        for intf in h.intfList():
            print(f"\n[{h.name}] {intf}:")
            print(h.cmd(f"tc qdisc show dev {intf}"))

    s1 = net.get("s1")
    for intf in s1.intfList():
        print(f"\n[s1] {intf}:")
        print(s1.cmd(f"tc qdisc show dev {intf}"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Custom Mininet topology"
                                     " launcher")
    parser.add_argument(
        "--clients",
        type=int,
        default=3,
        help="Number of client hosts to create (default: 3)",
    )
    parser.add_argument(
        "--info",
        action="store_true",
        help="Display detailed interface and queue information",
    )
    args = parser.parse_args()

    net = Mininet(
        topo=CustomTopo(n_clients=args.clients),
        link=TCLink,
        controller=None,
        autoSetMacs=True,
        autoStaticArp=True,
    )
    net.start()

    hs = net.get("hs")

    if args.info:
        show_network_info(net)

    print(f"\n{GREEN}Topology initialized successfully{RESET}\n")

    makeTerms(net.hosts)

    CLI(net)
    net.stop()

    print(f"\n{YELLOW}Network stopped and resources released{RESET}\n")
