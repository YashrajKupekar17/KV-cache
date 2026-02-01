# Run this Python script to find test keys
import hashlib

def get_shard(key):
    digest = hashlib.md5(key.encode()).hexdigest()
    return int(digest, 16) % 3

# Find keys for each shard
test_keys = {
    0: [],
    1: [],
    2: []
}

for word in ['foo', 'bar', 'baz', 'hello', 'world', 'test', 'key', 'value', 
             'alice', 'bob', 'charlie', 'data', 'cache', 'store', 'node',
             'apple', 'banana', 'cherry', 'dog', 'cat', 'elephant']:
    shard = get_shard(word)
    test_keys[shard].append(word)
    
for shard, keys in test_keys.items():
    print(f"Shard {shard} (Primary: node{shard+1}): {keys[:5]}")