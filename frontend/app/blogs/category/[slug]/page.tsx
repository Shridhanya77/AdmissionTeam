import type { Metadata } from "next";
import { notFound } from "next/navigation";
import JsonLd from "@/components/JsonLd";
import BlogListing from "@/components/blogs/BlogListing";
import { ApiError, blogs } from "@/lib/api";
import {
  blogPageCount,
  loadBlogCategories,
  loadBlogCollection,
  parseBlogPage,
  parseBlogQuery,
} from "@/lib/blog-listing";
import { pageMetadata } from "@/lib/seo";
import { breadcrumbJsonLd } from "@/lib/structured-data";
import { cmsMetadata } from "@/lib/cms";

type CategoryPageProps = {
  params: { slug: string };
  searchParams: { q?: string; page?: string };
};

async function loadCategory(slug: string) {
  try {
    const page = await blogs.categories();
    return page.results.find((category) => category.slug === slug) ?? null;
  } catch (reason) {
    if (reason instanceof ApiError && reason.status === 404) return null;
    throw reason;
  }
}

export async function generateMetadata({ params, searchParams }: CategoryPageProps): Promise<Metadata> {
  const category = await loadCategory(params.slug);
  const query = parseBlogQuery(searchParams.q);
  if (!category) {
    const fallback = pageMetadata({
      title: "Blog category | AdmissionTeam",
      description: "Articles from AdmissionTeam.",
      path: `/blogs/category/${params.slug}`,
      index: false,
    });
    return cmsMetadata(`/blogs/category/${params.slug}`, fallback);
  }
  const fallback = pageMetadata({
    title: `${category.name} articles | AdmissionTeam`,
    description: category.description || `Articles about ${category.name} from AdmissionTeam.`,
    path: query
      ? `/blogs/category/${category.slug}?q=${encodeURIComponent(query)}`
      : `/blogs/category/${category.slug}`,
    index: !query,
  });
  const metadata = await cmsMetadata(`/blogs/category/${category.slug}`, fallback);
  if (query) metadata.robots = { index: false, follow: true };
  return metadata;
}

export default async function BlogCategoryPage({ params, searchParams }: CategoryPageProps) {
  const category = await loadCategory(params.slug);
  if (!category) notFound();
  const page = parseBlogPage(searchParams.page);
  const { categories, error: categoryError } = await loadBlogCategories();
  const articleResult = await loadBlogCollection(() => blogs.byCategory(category.slug, page));
  const posts = articleResult.page.results;
  const total = articleResult.page.count ?? posts.length;

  return (
    <main>
      <JsonLd
        data={breadcrumbJsonLd([
          { name: "Home", url: "/" },
          { name: "Blogs", url: "/blogs" },
          { name: category.name, url: `/blogs/category/${category.slug}` },
        ])}
      />
      <BlogListing
        eyebrow={category.name}
        title={category.name}
        description={category.description || `Articles about ${category.name}.`}
        categories={categories}
        activeCategory={category.slug}
        featured={[]}
        posts={posts}
        recommended={[]}
        page={page}
        pageCount={blogPageCount(total)}
        total={total}
        error={categoryError || articleResult.error}
        formAction="/blogs/"
        paginationBase={`/blogs/category/${category.slug}/`}
      />
    </main>
  );
}
