# Security

Please do not open a public issue for a security problem. Use
[private vulnerability reporting](https://github.com/aimanmalib/gantang-penilai/security/advisories/new). You get an answer within a week.

What matters most here:

- anything that lets the scoring server return a score of another adapter than the one it names;
- a package that the server loads although its bytes or its family are wrong;
- a way to make the registration tool sign something else than a registration on Ethereum Sepolia.

The signing key is not in this repository, in the image or on the server. Problems in Telegraph's node, contracts or kit belong to
[their own project](https://github.com/telegraphprotocol). Please do not run load tests against the live server: the node uses it.
