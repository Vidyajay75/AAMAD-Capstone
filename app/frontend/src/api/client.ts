/**
 * Workflow API seam. The functions are the SAD §4 operations.
 * They call the in-browser stand-in. They do not call a server.
 * @integration.eng replaces this module with the HTTP client and sends `X-Role`.
 */
export {
  armFailure,
  openApprovalItem,
  readQuestion,
  recordApproval,
  replaceDraft,
  resetStandIn,
  submitQuestion,
} from "./stand-in";
