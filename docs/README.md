# Unmanaged inference traffic

Until now, TMForum as focused on metrics and KPIs that measure inference traffic that we already know: inference sourced or destined in a managed source, or seen at an LLM proxy (MODaaS). That network can be a communication service provider or a managed service.

Cisco’s 2026 report, *AI Impact on Wide Area Networks*, concludes that this traffic will not behave like the web:

- By 2035, about one quarter of network traffic is projected to be AI inference.
- Inference is small today and growing fast: about 10x year-over-year in token consumption, and about 4x in eight months on some service-provider measurements.
- Inference flows last about twice as long, because content is generated token by token.
- Median web flow rates are about 10x higher. Inference is smoother and sustained, not bursty.
- About 9% of inference flows are upstream-heavy, versus about 0.5% of typical web flows, because prompts and agent context travel upstream.
- An agent can generate up to 450% more traffic per task, and about 70% of that is inference. Network degradation on that path impairs the agent.
- With agentic AI, enterprise traffic growth could be about 9x by 2035, versus about 2.5x without it. Consumer traffic could grow about 6.6x.

Therefore, there is a high level of interest from CSP to identify and measure inference network traffic using AI techniques. But once that traffic has been identified, what can be done with this intelligence? how can CSP optimize their resources based on this information? or moreover, how can CSP monetize using this information?

The goal of this project is to identify and measure customer inference traffic that we do not manage, and to use that measurement to create and modify network policies. The impact of this project is most important at cell sites, where AI traffic can stress the radio and the backhaul. The customer experience is the AI-inference experience: when the path between the customer and the model degrades, the inference experience degrades with it.

Example metrics of interest, taken from the Cisco 2026 report:

- Inference traffic volume, and its share of traffic on the radio and the backhaul
- Flow duration
- Flow rate
- Upstream versus downstream volume
- Traffic per task, and the share of that task that is inference
- Latency on the path between the customer and the model

Some of the propossed closed loop include:

- At a cell site, Opanga detects unmanaged inference and its volume, duration, flow rate, and upstream share. Cisco assurance compares that with stress on the backhaul. The controller changes the backhaul QoS policy to prioritize those inference flows, for example by raising their class or queue, and the agentic platform checks whether the inference experience improved. The radio is not managed in this loop. Telstra is the network where it runs.
- When a high ratio of connectivity inference failures is detected, the agentic platform finds the link that is losing packets and re-routes the traffic.



The champions for this project are:

- Telstra

The participant for this projects are:

- Cisco: assurance analytics platform, network controller, and agentic platform
- [Opanga](https://www.opanga.com/network-intelligence): sensors and AI/ML that detect the traffic, measuring each customer session by application and by cell



The references are TM Forum documents and the Cisco 2026 report.

## References

- [Model-as-a-Service (GB1085 v1.0.0)](/cursor/stores/self/uploads/GB1085_Model_as_a_Service_MODaaS_v1.0.0%20%282%29.pdf). How communication service providers deliver and monetize AI workloads. Enterprise customers express business intent, such as quality of service and budget, for AI inference traffic, and the network is measured on experience outcomes. Copies: [PDF](/cursor/stores/self/uploads/GB1085_Model_as_a_Service_MODaaS_v1.0.0%20%282%29.pdf) and [Word](/cursor/stores/self/uploads/GB1085_Model_as_a_Service_MODaaS_v1.0.0%20%281%29.docx). Background: [AI traffic changes everything](https://inform.tmforum.org/research-and-analysis/proofs-of-concept/ai-traffic-changes-everything-networks-have-to-deliver-outcomes-not-connectivity).
- [Inference Governance (IG1553H)](https://www.tmforum.org/resources/introductory-guide/metrics-and-observations-v3-4-0-tr292g/). Introductory guide *Trusted Multi-Cloud Agent Orchestration & Inference Governance*, under the Autonomous Cloud Native practice. How to govern, track, and manage distributed AI inference and agentic workloads across hybrid and multi-cloud environments.
- [Intent-Based Metrics Ontology (TR292G v3.6.0)](/cursor/stores/self/uploads/TR292G_Metrics_and_Observations_v3.6.0.docx). *Metrics and Observations* is the data model and vocabulary for intent-based requirements. Networks track contextual metrics, such as latency averaged over a subset of AI users or resources, without exposing the implementation. The published guide is [TR292G v3.5.0](https://www.tmforum.org/resources/introductory-guide/metrics-and-observations-v3-5-0-tr292g/).
- [Cisco AI traffic impact analysis](https://www.cisco.com/site/us/en/solutions/artificial-intelligence/mass-scale-infrastructure/ai-network-traffic-infographic.html). How AI changes network traffic at mass scale. The full reference is [AI Impact on Wide Area Networks, Cisco Report 2026](/cursor/stores/self/uploads/ai-network-traffic-report%20%281%29.pdf).
- [GAme-X](https://inform.tmforum.org/research-and-analysis/proofs-of-concept/ai-traffic-changes-everything-networks-have-to-deliver-outcomes-not-connectivity). TM Forum proof of concept on AI traffic: networks deliver measurable experience outcomes, not connectivity alone.

## Identifying and measuring inference traffic

TM Forum does not publish a standalone deep packet inspection guide for inference. Identification is intent-based: the customer states the inference workload, and the network assures the outcome. Game-X Phase II and GB1085 describe that control plane. Measurement uses active probing, network telemetry, OpenTelemetry, and an assurance graph in an observe-plan-act loop.

Metrics sit in two layers.

Model gateway (GB1085):

- Input, output, and total tokens per request, tenant, or agent
- End-to-end inference duration, time to first token, and time per output token
- Requests per second and tokens per second
- Model error rate, fallback and routing, and guardrail compliance

Network transport (TR292G and GB988):

- Average and p99 one-way and round-trip latency
- Uplink throughput
- Jitter and packet loss
- Expected demand not served, intent compliance, and SLA violation rate (IG1293 and TMF921)

Related public pages: [Game-X](https://inform.tmforum.org/research-and-analysis/proofs-of-concept/ai-traffic-changes-everything-networks-have-to-deliver-outcomes-not-connectivity), [GB1085](https://www.tmforum.org/resources/guidebook/gb1085-model-as-a-service-modaas-v1-0-0/), [TR292G v3.6.0](https://www.tmforum.org/resources/introductory-guide/tr292g-metrics-and-observations-v3-6-0/), [Multi-agent networks](https://www.tmforum.org/catalysts/projects/C25.0.844/multiagent-networks-smarter-innovation), [GB988](https://www.tmforum.org/resources/standard/gb988-tm-forum-metrics-definitions-v26-0/).

## What we measure

- Request volume over time
- Latency from request to response, including latency over a defined set of AI users or resources
- Traffic by model, route, and caller
- Quality of service and budget intent for inference
- Errors and retries

## Status

The measurement sources and the collection method are still open. Once those are chosen, this file will record the method and how to read the results.
