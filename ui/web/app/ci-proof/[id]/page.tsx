// Throw-away proof for #96 (reverted): a dynamic page without generateStaticParams type-checks but cannot be exported.
export default function Page({ params }: { params: Promise<{ id: string }> }) {
  void params;
  return <p>proof</p>;
}
