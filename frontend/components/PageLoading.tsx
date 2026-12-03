import Image from "next/image";
import styles from "./PageLoading.module.css";

export default function PageLoading() {
  return (
    <div className={styles.overlay} aria-busy="true" aria-live="polite">
      <div className={styles.card} role="status" aria-label="Loading AdmissionTeam">
        <div className={styles.brandFrame}>
          <Image
            src="/branding/loading-mark.png"
            alt=""
            width={48}
            height={48}
            sizes="48px"
          />
        </div>
        <span className={styles.label}>LOADING</span>
      </div>
    </div>
  );
}
