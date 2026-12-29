---
name: software-architecture
description: Design the components, data model, contracts and risks of a first version from its requirements.
---

# Architecture of a first version

1. Draw the main path first: who starts it, which component receives it, what is stored, what comes back.
2. Give every component one requirement that justifies it. No requirement, no component.
3. Prefer one process and one database until a measured reason asks for more. Queues, microservices and caches are answers
   to problems you can show.
4. Data model: entities, keys, relations, who owns each record. Decide now how the data of two customers stay separate.
5. Contracts between parts: names, types, errors. Changing a contract later costs more than changing any code.
6. For each external dependency: what happens when it is slow, down, more expensive or gone.
7. State what is expensive to undo (data format, platform, identity of users) and decide those with evidence. Leave the rest
   simple.
8. Write two alternatives you discarded and why.
