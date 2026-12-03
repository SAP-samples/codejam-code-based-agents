# Understanding Generative AI Hub in SAP AI Core

[SAP AI Core](https://help.sap.com/docs/sap-ai-core/sap-ai-core-service-guide/what-is-sap-ai-core) is a service within the SAP Business Technology Platform. It's designed to manage the execution and operations of AI assets in a standardized and hyperscaler-agnostic manner. User can access generative AI capabilities, like foundation models -- LLMs, Embeding models, relational -- from SAP and their partners, through the [generative AI hub](https://help.sap.com/docs/sap-ai-core/sap-ai-core-service-guide/generative-ai-hub-in-sap-ai-core-7db524ee75e74bf8b50c167951fe34a5).

[SAP AI Launchpad](https://help.sap.com/docs/ai-launchpad) is the UI for SAP AI Core and Generative AI Hub and is a multitenant SaaS application on SAP BTP. You can use it to try out or deploy models, to start training, and evaluation jobs, build orchestration pipelines and much more.

[SAP AI Launchpad](https://help.sap.com/docs/ai-launchpad) is a SaaS application on SAP BTP to manage AI use cases (scenarios) across multiple instances of AI runtimes (such as SAP AI Core). SAP AI Launchpad also provides generative AI capabilities via the Generative AI Hub.

## Open SAP Business Technology Platform

👉 Open the SAP BTP subaccount: [`GenAI CodeJam`](https://emea.cockpit.btp.cloud.sap/cockpit/?idp=a7rg4vxjp.accounts.ondemand.com#/globalaccount/275320f9-4c26-4622-8728-b6f5196075f5/subaccount/a5a420d8-58c6-4820-ab11-90c7145da589?layout=TwoColumnsMidExpanded).

## Check Out the Subaccount

👉 Go to **Instances and Subscriptions**.

![BTP Cockpit](/exercises/data/images/btp-subaccount.png)

You should see an **SAP AI Core** service instance and an **SAP AI Launchpad** application subscription.

The `extended` plan of SAP AI Core service instance is needed to access capabilities of Generative AI Hub.

👉 Open and copy the content of the SAP AI Core service key `codejam-genai-sk`. You will need it in the next exercise.

![instances and subscriptions](/exercises/data/images/instances_subscriptions.png)

[Next exercise](01-setup-dev-space.md)
