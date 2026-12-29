/** A public page deliberately accepted in an Alice browser task. Never take a
 * navigation target from the returned page, an agent's report or a login form. */
export function devicePage(start?: string, admitted?: string[]) {
  if (
    !start ||
    !admitted?.length ||
    !start.startsWith("https://") ||
    /[\u0000-\u0020\u007f\\]/.test(start)
  )
    return null;
  try {
    const page = new URL(start);
    if (
      page.username ||
      page.password ||
      page.port ||
      !admitted.includes(page.origin) ||
      !/^(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,63}$/.test(
        page.hostname,
      ) ||
      /\.(?:local|localhost|internal|home|lan)$/.test(page.hostname)
    )
      return null;
    // Hand over the original public page without transferring query credentials,
    // fragments or a hosted session to a signed-in local browser.
    if (page.search || page.hash) return page.origin + "/";
    return page.href;
  } catch {
    return null;
  }
}
