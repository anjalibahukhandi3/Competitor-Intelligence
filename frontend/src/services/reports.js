import { reportsApi } from './api'

/**
 * The API lists reports one competitor at a time. This gathers them for several,
 * newest first, each with its competitor's name. A competitor whose list fails
 * to load is left out.
 */
export async function fetchReportsFor(competitors, sizePerCompetitor = 20) {
  const pages = await Promise.all(
    competitors.map(async (competitor) => {
      try {
        const { data } = await reportsApi.listForCompetitor(competitor.id, 1, sizePerCompetitor)
        return {
          total: data.total ?? data.items.length,
          items: data.items.map((report) => ({
            ...report,
            competitor_name: competitor.company_name,
          })),
        }
      } catch (err) {
        console.error(`Failed to load reports for ${competitor.company_name}:`, err)
        return { total: 0, items: [] }
      }
    })
  )

  return {
    total: pages.reduce((sum, page) => sum + page.total, 0),
    items: pages
      .flatMap((page) => page.items)
      .sort((a, b) => new Date(b.created_at) - new Date(a.created_at)),
  }
}
