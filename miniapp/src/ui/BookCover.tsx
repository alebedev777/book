export function BookCover({
  image,
  title,
  photo,
  working = false,
}: {
  image?: string;
  title: string;
  photo: string | null;
  working?: boolean;
}) {
  return (
    <div className={`cover ${working ? "working" : ""}`}>
      <div className="cover-art">
        {image ? <img src={image} alt="" /> : <div className="art-fallback" />}
        <div className="cover-shade" />
        {photo && (
          <div className="cover-photo">
            <img src={photo} alt="" />
          </div>
        )}
        <div className="cover-copy">
          <strong>{title}</strong>
        </div>
      </div>
    </div>
  );
}
