"use client";

import Image from "next/image";
import Link from "next/link";
import { collegeDirectoryPath } from "@/lib/college-urls";

export default function Footer() {
  return (
    <footer className="bg-primary text-white py-10 mt-12">
      <div className="max-w-6xl mx-auto px-4 grid md:grid-cols-3 gap-8">
        <div className="flex items-center space-x-2">
          <Image
            src="/branding/admissionteam-logo.png"
            alt="AdmissionTeam — Discover, Compare, Get Admitted"
            width={2146}
            height={733}
            className="h-auto w-56"
            unoptimized
          />
        </div>
        <div>
          <h4 className="font-medium mb-2">Explore</h4>
          <ul className="space-y-1">
            <li><Link href="/" className="hover:underline">Home</Link></li>
            <li><Link href="/schools/" className="hover:underline">Schools</Link></li>
            <li><Link href={collegeDirectoryPath("MANAGEMENT")} className="hover:underline">Management Colleges</Link></li>
            <li><Link href={collegeDirectoryPath("ENGINEERING")} className="hover:underline">Engineering Colleges</Link></li>
          </ul>
        </div>
        <div>
          <h4 className="font-medium mb-2">Legal</h4>
          <ul className="space-y-1">
            <li><Link href="/privacy" className="hover:underline">Privacy Policy</Link></li>
            <li><Link href="/terms" className="hover:underline">Terms of Service</Link></li>
          </ul>
        </div>
      </div>
      <div className="text-center text-sm mt-6">
        © {new Date().getFullYear()} AdmissionTeam. All rights reserved.
      </div>
    </footer>
  );
}
