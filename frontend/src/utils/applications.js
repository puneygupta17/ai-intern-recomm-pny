/** The recruiter's allowed next statuses (design §9.4). Used to build the menu; the server enforces it. */
export const RECRUITER_NEXT = {
  applied: ['under_review', 'rejected'],
  under_review: ['shortlisted', 'rejected'],
  shortlisted: ['selected', 'rejected'],
}

export function nextStatuses(status) {
  return RECRUITER_NEXT[status] || []
}
