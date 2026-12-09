

from watching a design video of it, I now have a mental model, let me share it with you in breif

A normal system is built upon logic, but an agentic AI system built on human behaviour. 
here the human is "Senior Engineer", and we are trying to mimic his behaviour while reviewing. 

Why do we need an Review agent? one great line - "Create the necessity intentionally."
- Because a human cannot do the same work efficiently for every repeated work. They may feel fatigue. And one more pain point, the wait on each PR review, a senior engineer may not be available for every PR, and it may take days for review and comments etc. 

So here is how we build it. 
Here is the mental modal that I have in my mind. 
github webhook triggers when PR is raised and pushes it to a queue it can be Redis ARQ or Rabbit MQ - this is required because we need to decouple the github service. Decoupling
helps to build good systems (actually I need more points to backup)

Then the PR request details is given from Queue to an Orchestrator here it is LangGraph, here is does the fan in means it is capable to dividing and passing the work to more agents

orchestrator creates 4 agents working in parallel each one individually views in different human point of view - security, quality, documentation, testing views, and the orchestrator
is also capable of building the necessary context,

getting the necessary context is another big task. There can be 3 types of memories, one is the active context; here it is the necessary code repo context; the git diff etc, second is the episodic context; A senior reviewers context; A timeseries data for the decisions taken, last is rules and structural memory; this is like a protocol to follow for each review. 

for getting the memory, we can use 3 different databases or instead we can only get one - tiger db which has pgvector db, DiskANN for time series for faster fetch with indexing, and postgres for structural memory, if not by this we may have difficulty in maintenance, synchronization, data backups. 


then after the 4 agents done the work, the aggregator does the cleaning, dedups etc. (fan out)

After aggregator - with the confidence score we may decide whether it is required for the HITL - Human In The Loop. with low confidence it involves human for the decision. 
After the decision the PR is raised. I am not sure what the service to be used as an aggregator. 

All the agents output is stored as time series data for future reference. 