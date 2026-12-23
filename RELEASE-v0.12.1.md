CLIO Marketplace 0.12.1 updates the science log guide and pins Compute to relay 2.0.10.

### A plainer science log guide
`science-log` 1.5.1 rewrites `run-a-study` as a short, general guide that gives its reasons. A conclusion now also says what the method cannot detect by design, so a reader knows where a result stops. `scientific-method` and `factorio` follow the same guide.

### Compute on relay 2.0.10
The `clio-relay` plugin is pinned to relay 2.0.10 (`clio-relay` 1.6.305). A finished run's outputs are found where the package wrote them, so its checks see the results. A build or check job with no measured time is sized before it is submitted, and an operation the scheduler never received no longer shows as a job.

See the [CHANGELOG](CHANGELOG.md).
