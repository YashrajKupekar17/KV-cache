
# Final Project: Distributed KV-Cache


## Part A: My Implementation

---

### Architecture

This project is a **distributed key-value cache system** built using Python and `asyncio`.
Instead of storing all data on a single server, the system runs **three nodes**, and data is split across them.

Each node:

* Runs an asynchronous TCP server
* Maintains its own in-memory key-value store
* Knows about all other nodes in the cluster
* Can forward requests to the correct node if needed

Clients can connect to **any node** using TCP (for example, with `nc`).
The client does not need to know where the data is stored. The server handles all routing internally.

All nodes follow the same shard configuration, so every node makes the same routing decision for a given key.

---

### Sharding

Sharding is used to decide **which node is responsible for a key**.

The sharding logic works as follows:

1. The key string is hashed using the `md5` hash function
2. The hash is converted into a large integer
3. Modulo is applied using the total number of shards
4. The resulting shard number decides the primary node

Each shard is permanently mapped to one primary node.

Because of this design:

* The same key always maps to the same shard
* All nodes agree on where a key belongs
* Requests can be safely forwarded without confusion

If a client sends a request to a node that is **not the primary**, the node forwards the request to the correct primary node and relays the response back to the client.

---

### Replication

Replication is implemented to **increase data safety**.

For every shard:

* There is one primary node
* There is one replica node

Replication rules:

* Only `PUT` and `DELETE` operations are replicated
* `GET` requests are always served locally
* Replication happens **after** the primary write succeeds

Replication flow:

1. Client sends a write request
2. Primary node stores the data locally
3. Primary node forwards the same write to the replica node
4. Replica node stores a copy of the data

To prevent infinite replication loops:

* Replica writes are marked with a special flag `__replica__`
* When a node sees this flag, it executes the write but does not replicate it again

This ensures that each write is replicated exactly once.

---

### Error Handling and Reliability

The system is designed to be **fault-tolerant**.

Key safety measures:

* Network calls use timeouts to avoid hanging forever
* All forwarding and replication calls are wrapped in try-except blocks
* Errors are logged instead of crashing the server

If replication fails:

* The primary write still succeeds
* The error is logged for debugging
* The system continues running normally

This prevents temporary node failures from breaking the whole system.

---

### Challenges Faced

**1. Hashing and shard consistency**
Initially, different nodes produced different shard results for the same key, which caused incorrect routing.

*Solution:*
We standardized hashing using `hashlib.md5` and modulo with the total number of shards.
This ensured consistent shard mapping across all nodes.

---

**2. Infinite replication loops**
Replica nodes were re-replicating writes, causing infinite loops and high network traffic.

*Solution:*
A special internal marker `__replica__` was added.
Replica requests are detected and skipped during replication.

---

**3. Replica marker interfering with command parsing**
The `__replica__` marker caused parsing issues for normal commands.

*Solution:*
The marker is removed before parsing the command, but still used internally for logic checks.

---

**4. Replica node failures and timeouts**
Sometimes replica nodes were unreachable or slow, causing exceptions.

*Solution:*
Timeouts, error handling, and logging were added.
Replication failures do not crash the server.

---

**5. Debugging request routing**
It was difficult to understand why some requests were forwarded and others executed locally.

*Solution:*
Detailed logs were added showing:

* Key
* Shard number
* Primary node
* Current node

This made debugging much easier.

---

## Part B: Beyond the Basics (Research Write-up)


### Failure Detection

In a distributed system, many nodes work together, so it is important to know when one of them stops working. A node can fail because the machine crashes, the process stops, or the network connection breaks. To detect this, nodes usually send small messages to each other regularly to say that they are alive. These messages are called heartbeats. If a node stops sending heartbeats for some time, other nodes start to suspect that it might have failed.

One difficult part of failure detection is telling the difference between a slow node and a dead node. A slow node is still running but responding late because of high load or network delay. A crashed node does not respond at all. If the system reacts too quickly, it may wrongly mark a slow node as dead. If it waits too long, real failures are detected very late. Because of this, failure detection is never perfect.

Redis Cluster handles this by using agreement between nodes. First, a node is marked as possibly failed. If many nodes report that they cannot reach it, then it is marked as failed. This reduces wrong decisions and makes failure detection more reliable.

---

### Automatic Failover

Automatic failover means that the system can recover by itself when a node fails. In a sharded system, each shard has a primary node and one or more replica nodes. The primary handles writes, and the replica keeps a copy of the data. If the primary crashes, the system must quickly choose a replica to become the new primary.

This promotion cannot be done blindly. If two replicas think they are primary at the same time, the system can end up with inconsistent data. To prevent this, a decision process is needed. In Redis Cluster, replicas take part in a voting process. A replica asks other nodes for permission to become the new primary. Only if a majority agrees does the promotion happen.

Once a replica becomes primary, other nodes update their routing information and start sending new requests to it. Automatic failover improves availability, but it can still have problems, such as short downtime or losing very recent writes. Even with these issues, automatic failover is essential for real-world systems.

---

### Handling Network Partitions

A network partition happens when the network splits the cluster into parts that cannot talk to each other. For example, Node 1 and Node 2 can communicate, but Node 3 is completely disconnected. In this situation, each group might think the other group has failed and continue working independently.

This can lead to a problem called split-brain. Split-brain happens when two parts of the system both believe they are the correct cluster and accept writes. When the network heals, the system ends up with conflicting data that is hard to fix.

To prevent split-brain, systems use majority rules. Only the side of the partition that has more than half of the nodes is allowed to accept writes. The smaller side stops accepting writes until the network recovers. This behavior is closely related to the CAP theorem, which states that a distributed system cannot fully guarantee consistency, availability, and partition tolerance at the same time. Redis Cluster chooses consistency and partition tolerance, meaning it may sacrifice availability during network issues to keep data correct.

---

### Consistency vs Availability Trade-offs

Replication can be done in two ways: synchronous and asynchronous. In synchronous replication, the primary node writes data and waits until the replica confirms the write before replying to the client. This gives strong consistency because data is safely stored on multiple nodes before the client gets a response. However, this approach is slower and reduces availability if replicas are slow or unreachable.

In asynchronous replication, the primary node replies to the client immediately after writing locally. The replica is updated later. This makes the system fast and highly available, but it introduces a risk of data loss if the primary crashes before the replica is updated.

Redis Cluster mainly uses asynchronous replication because Redis is designed for speed. Small chances of data loss are accepted in exchange for better performance. Applications that need stronger guarantees usually handle this at a higher level, such as retrying writes or storing data in multiple systems.

---

### References

Redis Cluster Documentation
[https://redis.io/docs/management/scaling/](https://redis.io/docs/management/scaling/)

CAP Theorem Explained
[https://www.ibm.com/topics/cap-theorem](https://www.ibm.com/topics/cap-theorem)

Failure Detection in Distributed Systems
[https://martinfowler.com/articles/patterns-of-distributed-systems/](https://martinfowler.com/articles/patterns-of-distributed-systems/)

