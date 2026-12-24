/** Some problems arrive as the name of an error, such as ConnectError. They all mean the same to a reader. */
export const inPlainWords = (problem: string): string =>
  !problem || /^\w*(Error|Timeout|Exception)$/.test(problem) ? "the site didn't answer" : problem;
