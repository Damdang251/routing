####################################################
# LSrouter.py
# Name:Lê Văn Đam
# HUID:24020428
#####################################################

from router import Router
from packet import Packet

class LSrouter(Router):
   

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        self.seq_num = 0
        self.ports = {}
        self.link_states = {}
        self.link_states[self.addr] = (0, {})
        self.forwarding_table = {}

    def refresh_my_ls(self):
        self.seq_num = self.seq_num + 1
        adj = {}
        for p in self.ports:
            nb, cost = self.ports[p]
            if nb not in adj:
                adj[nb] = cost
            else:
                if cost < adj[nb]:
                    adj[nb] = cost
        self.link_states[self.addr] = (self.seq_num, adj)

    def build_forwarding_table(self):
        graph = {}
        for node in self.link_states:
            _, adj = self.link_states[node]
            graph[node] = adj

        dist = {}
        prev = {}
        visited = {}

        dist[self.addr] = 0

        while True:
            cur_node = None
            cur_dist = None

            for node in dist:
                if node in visited:
                    continue
                d = dist[node]
                if cur_dist is None or d < cur_dist:
                    cur_dist = d
                    cur_node = node

            if cur_node is None:
                break

            visited[cur_node] = True
            neighbors = graph.get(cur_node, {})

            for nb in neighbors:
                if nb in visited:
                    continue
                edge_cost = neighbors[nb]
                new_dist = cur_dist + edge_cost
                if nb not in dist:
                    dist[nb] = new_dist
                    prev[nb] = cur_node
                else:
                    if new_dist < dist[nb]:
                        dist[nb] = new_dist
                        prev[nb] = cur_node

        nb_to_port = {}
        for p in self.ports:
            nb, cost = self.ports[p]
            if nb not in nb_to_port:
                nb_to_port[nb] = p
            else:
                old_p = nb_to_port[nb]
                old_cost = self.ports[old_p][1]
                if cost < old_cost:
                    nb_to_port[nb] = p

        new_ft = {}
        for dst in dist:
            if dst == self.addr:
                continue
            step = dst
            while step in prev:
                parent = prev[step]
                if parent == self.addr:
                    break
                step = parent

            if step in prev and prev[step] == self.addr:
                next_hop = step
            else:
                next_hop = dst

            if next_hop in nb_to_port:
                new_ft[dst] = nb_to_port[next_hop]

        self.forwarding_table = new_ft

    def flood_ls(self, origin, seq, adj, skip_port=None):
        payload = {
            "origin": origin,
            "seq": seq,
            "links": adj,
        }
        text = str(payload)
        for p in self.ports:
            if skip_port is not None and p == skip_port:
                continue
            nb, _ = self.ports[p]
            pkt = Packet(Packet.ROUTING, self.addr, nb, text)
            self.send(p, pkt)

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        if packet.is_traceroute:
            dst = packet.dst_addr
            if dst in self.forwarding_table:
                out_port = self.forwarding_table[dst]
                self.send(out_port, packet)
        else:
            if port not in self.ports:
                return
            data = eval(packet.content)
            if type(data) is not dict:
                return

            origin = data.get("origin")
            seq = data.get("seq")
            links = data.get("links")

            if origin is None or seq is None or type(links) is not dict:
                return
            if origin == self.addr:
                return

            clean_links = {}
            for k in links:
                clean_links[k] = links[k]

            if origin not in self.link_states:
                self.link_states[origin] = (seq, clean_links)
                self.build_forwarding_table()
                self.flood_ls(origin, seq, clean_links, skip_port=port)
            else:
                old_seq, old_links = self.link_states[origin]
                if seq > old_seq:
                    changed = (clean_links != old_links)
                    self.link_states[origin] = (seq, clean_links)
                    if changed:
                        self.build_forwarding_table()
                    self.flood_ls(origin, seq, clean_links, skip_port=port)

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        self.ports[port] = (endpoint, cost)
        self.refresh_my_ls()
        self.build_forwarding_table()
        _, adj = self.link_states[self.addr]
        self.flood_ls(self.addr, self.seq_num, adj)

    def handle_remove_link(self, port):
        """Handle removed link."""
        if port in self.ports:
            del self.ports[port]
        self.refresh_my_ls()
        self.build_forwarding_table()
        _, adj = self.link_states[self.addr]
        self.flood_ls(self.addr, self.seq_num, adj)

    def handle_time(self, time_ms):
        """Handle current time."""
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            _, adj = self.link_states[self.addr]
            self.flood_ls(self.addr, self.seq_num, adj)

    def __repr__(self):
        """Representation for debugging in the network visualizer."""
        return f"LSrouter(addr={self.addr})"