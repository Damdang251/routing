####################################################
# LSrouter.py
# Name:Lê Văn Đam
# HUID:24020428
#####################################################



from packet import Packet
from router import Router


class DVrouter(Router):
    """Distance vector routing protocol implementation.

    Add your own class fields and initialization code (e.g. to create forwarding table
    data structures). See the `Router` base class for docstrings of the methods to
    override.
    """

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        self.ports = {}
        self.neighbor_dvs = {}
        self.routes = {}
        self.routes[self.addr] = (0, self.addr, None)
        self.forwarding_table = {}

    def get_my_dv(self):
        my_dv = {}
        for dst in self.routes:
            cost_val = self.routes[dst][0]
            my_dv[dst] = cost_val
        return my_dv

    def update_routes(self):
        new_routes = {}
        new_routes[self.addr] = (0, self.addr, None)

        for p in self.ports:
            nb, c = self.ports[p]
            if c < 16:
                if nb not in new_routes:
                    new_routes[nb] = (c, nb, p)
                else:
                    if c < new_routes[nb][0]:
                        new_routes[nb] = (c, nb, p)

        for p in self.ports:
            nb, link_c = self.ports[p]
            if link_c >= 16:
                continue
            if nb not in self.neighbor_dvs:
                continue

            nb_dv = self.neighbor_dvs[nb]
            for dst in nb_dv:
                if dst == self.addr:
                    continue
                total_c = link_c + nb_dv[dst]
                if total_c >= 16:
                    total_c = 16

                if total_c < 16:
                    if dst not in new_routes:
                        new_routes[dst] = (total_c, nb, p)
                    else:
                        if total_c < new_routes[dst][0]:
                            new_routes[dst] = (total_c, nb, p)

        changed = (new_routes != self.routes)
        self.routes = new_routes

        new_ft = {}
        for dst in self.routes:
            if dst == self.addr:
                continue
            c, _, out_p = self.routes[dst]
            if c < 16:
                if out_p is not None:
                    new_ft[dst] = out_p
        self.forwarding_table = new_ft

        return changed

    def send_dv(self):
        my_dv = self.get_my_dv()
        for p in self.ports:
            nb, _ = self.ports[p]
            dv_send = {}

            for dst in my_dv:
                if dst == self.addr:
                    dv_send[dst] = 0
                else:
                    info = self.routes.get(dst)
                    next_hop = None
                    if info is not None:
                        next_hop = info[1]

                    if next_hop == nb:
                        dv_send[dst] = 16
                    else:
                        dv_send[dst] = my_dv[dst]

            pkt = Packet(Packet.ROUTING, self.addr, nb, str(dv_send))
            self.send(p, pkt)

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        if packet.is_traceroute:
            if packet.dst_addr in self.forwarding_table:
                out_port = self.forwarding_table[packet.dst_addr]
                self.send(out_port, packet)
        else:
            if port not in self.ports:
                return
            nb, _ = self.ports[port]
            raw = eval(packet.content)
            clean = {}
            if type(raw) is dict:
                for dst in raw:
                    val = int(raw[dst])
                    if val > 16:
                        val = 16
                    clean[dst] = val

            old_dv = self.neighbor_dvs.get(nb)
            if old_dv != clean:
                self.neighbor_dvs[nb] = clean
                if self.update_routes():
                    self.send_dv()

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        c = cost
        if c > 16:
            c = 16
        self.ports[port] = (endpoint, c)
        self.update_routes()
        self.send_dv()

    def handle_remove_link(self, port):
        """Handle removed link."""
        if port in self.ports:
            nb, _ = self.ports[port]
            del self.ports[port]

            still_connected = False
            for p in self.ports:
                if self.ports[p][0] == nb:
                    still_connected = True
                    break

            if not still_connected:
                if nb in self.neighbor_dvs:
                    del self.neighbor_dvs[nb]

        self.update_routes()
        self.send_dv()

    def handle_time(self, time_ms):
        """Handle current time."""
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self.send_dv()

    def __repr__(self):
        """Representation for debugging in the network visualizer."""
        return f"DVrouter(addr={self.addr})"